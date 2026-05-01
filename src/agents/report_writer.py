"""Report Writer Agent: composes the full structured report."""

from __future__ import annotations

import logging
from typing import Optional

from src.models.schemas import (
    PipelineContext, ReportSection, DraftReport, Settings, ResearchData,
    AnalysisResult,
)
from src.llm.client import LLMClient
from src.agents.base import BaseAgent

WRITER_SYSTEM = """你是一个专业的行业研究报告撰写专家。你的文章风格：
- 客观、专业、数据驱动
- 逻辑清晰，层次分明
- 语言精炼，避免空话套话
- 每个论点都应尽量有数据或事实支撑
- 使用Markdown格式，合理使用标题、列表、表格"""


class ReportWriterAgent(BaseAgent):
    def __init__(
        self,
        llm_client: LLMClient,
        config: Settings,
        logger: Optional[logging.Logger] = None,
    ):
        super().__init__(llm_client, config, logger)
        self.max_sections = config.depth_preset.report_max_sections
        self.language = config.report.language

    async def execute(self, context: PipelineContext) -> PipelineContext:
        context.stage = "report_writing"
        self._log_stage("开始撰写报告", context.topic)

        research = context.research_data
        analysis = context.analysis_result
        if not research:
            context.errors.append("report_writer: no research data")
            return context

        context_text = self._build_context(research, analysis)

        # Generate title
        title = await self._generate_title(context.topic, context_text)

        # Write each section
        sections = []

        sections.append(await self._write_executive_summary(
            context.topic, context_text))
        sections.append(await self._write_industry_overview(
            context.topic, context_text))
        sections.append(await self._write_market_size(
            context.topic, context_text, analysis))
        sections.append(await self._write_competitive_landscape(
            context.topic, context_text, analysis))
        sections.append(await self._write_key_trends(
            context.topic, context_text, analysis))
        sections.append(await self._write_risks_opportunities(
            context.topic, context_text, analysis))
        sections.append(await self._write_future_outlook(
            context.topic, context_text))

        sections = [s for s in sections if s and s.content]

        context.draft_report = DraftReport(
            topic=context.topic,
            title=title,
            sections=sections,
            sources=research.sources_cited if research else [],
            metadata={
                "language": self.language,
                "depth": context.depth,
                "sections_count": len(sections),
            },
        )
        self._log_stage("报告撰写完成", f"{len(sections)} sections")
        return context

    def _build_context(
        self,
        research: Optional[ResearchData],
        analysis: Optional[AnalysisResult],
    ) -> str:
        parts = []
        if research:
            parts.append(f"=== 研究成果 ===\n{research.raw_synthesis}")
            if research.sources_cited:
                parts.append(
                    f"来源: {chr(10).join(research.sources_cited[:20])}"
                )
        if analysis:
            if analysis.market_metrics:
                mm = analysis.market_metrics
                parts.append(
                    f"=== 市场指标 ===\n"
                    f"当前规模: {mm.market_size_current}\n"
                    f"预测规模: {mm.market_size_forecast}\n"
                    f"CAGR: {mm.cagr}"
                )
            if analysis.competitors:
                comp_text = "\n".join(
                    f"- {c.name}: 份额{c.market_share or '未知'}"
                    for c in analysis.competitors
                )
                parts.append(f"=== 竞争格局 ===\n{comp_text}")
            if analysis.trends:
                trend_text = "\n".join(
                    f"- {t.name} ({t.impact_level}影响, {t.timeframe}): "
                    f"{t.description[:100]}"
                    for t in analysis.trends
                )
                parts.append(f"=== 关键趋势 ===\n{trend_text}")
            if analysis.risks_opportunities:
                ro_text = "\n".join(
                    f"- [{r.category}] {r.name}: {r.description[:100]}"
                    for r in analysis.risks_opportunities
                )
                parts.append(f"=== 风险与机遇 ===\n{ro_text}")
            if analysis.swot_summary:
                parts.append(f"=== SWOT分析 ===\n{analysis.swot_summary}")
            if analysis.key_insights:
                parts.append(
                    "=== 关键洞察 ===\n" +
                    "\n".join(f"- {i}" for i in analysis.key_insights)
                )
        return "\n\n".join(parts)

    async def _generate_title(self, topic: str, ctx: str) -> str:
        user = (
            f"请为"{topic}"行业研究报告生成一个专业、吸引人的标题。只输出标题，不要其他内容。"
        )
        try:
            return await self.llm.generate(WRITER_SYSTEM, user, max_tokens=256)
        except Exception as e:
            self.logger.warning("Title generation failed: %s", e)
            return f"{topic} 行业深度研究报告"

    async def _write_executive_summary(
        self, topic: str, ctx: str
    ) -> ReportSection:
        user = (
            f"请为"{topic}"行业报告撰写执行摘要（400-600字）。\n"
            "必须包含：行业定义与范围、当前市场规模、"
            "2-3个最重要的趋势、核心发现与结论。\n\n"
            "研报资料：\n{ctx[:5000]}"
        )
        try:
            content = await self.llm.generate(
                WRITER_SYSTEM, user, max_tokens=2048
            )
            return ReportSection(heading="执行摘要", level=1, content=content)
        except Exception as e:
            self.logger.error("Executive summary failed: %s", e)
            return ReportSection(heading="执行摘要", level=1, content="")

    async def _write_industry_overview(
        self, topic: str, ctx: str
    ) -> ReportSection:
        user = (
            f"请为"{topic}"行业报告撰写行业概览章节（500-800字）。\n"
            "包括：行业定义与边界、产业链结构、发展历程简述、"
            "当前发展阶段与成熟度。\n\n"
            f"研报资料：\n{ctx[:5000]}"
        )
        try:
            content = await self.llm.generate(
                WRITER_SYSTEM, user, max_tokens=2048
            )
            return ReportSection(heading="行业概览", level=1, content=content)
        except Exception as e:
            self.logger.error("Industry overview failed: %s", e)
            return ReportSection(heading="行业概览", level=1, content="")

    async def _write_market_size(
        self,
        topic: str,
        ctx: str,
        analysis: Optional[AnalysisResult],
    ) -> ReportSection:
        metrics_text = ""
        if analysis and analysis.market_metrics:
            mm = analysis.market_metrics
            metrics_text = (
                f"已知数据: 当前规模={mm.market_size_current}, "
                f"预测={mm.market_size_forecast}, CAGR={mm.cagr}"
            )
        user = (
            f"请为"{topic}"行业报告撰写市场规模与增长章节（400-600字）。\n"
            f"{metrics_text}\n"
            "包括：历史增长轨迹、当前市场规模、增长驱动因素、"
            "未来预测、区域分布。\n\n"
            f"研报资料：\n{ctx[:4000]}"
        )
        try:
            content = await self.llm.generate(
                WRITER_SYSTEM, user, max_tokens=2048
            )
            return ReportSection(
                heading="市场规模与增长", level=1, content=content
            )
        except Exception as e:
            self.logger.error("Market size section failed: %s", e)
            return ReportSection(heading="市场规模与增长", level=1, content="")

    async def _write_competitive_landscape(
        self,
        topic: str,
        ctx: str,
        analysis: Optional[AnalysisResult],
    ) -> ReportSection:
        comp_text = ""
        if analysis and analysis.competitors:
            comp_text = "已知竞争企业:\n" + "\n".join(
                f"- {c.name}: 优势={c.strengths}, 劣势={c.weaknesses}"
                for c in analysis.competitors
            )
        user = (
            f"请为"{topic}"行业报告撰写竞争格局章节（500-800字）。\n"
            f"{comp_text}\n"
            "包括：市场集中度、主要参与者及其定位、竞争策略分析、"
            "最近并购/战略动作。\n\n"
            f"研报资料：\n{ctx[:4000]}"
        )
        try:
            content = await self.llm.generate(
                WRITER_SYSTEM, user, max_tokens=2048
            )
            return ReportSection(
                heading="竞争格局", level=1, content=content
            )
        except Exception as e:
            self.logger.error("Competitive landscape section failed: %s", e)
            return ReportSection(heading="竞争格局", level=1, content="")

    async def _write_key_trends(
        self,
        topic: str,
        ctx: str,
        analysis: Optional[AnalysisResult],
    ) -> ReportSection:
        trend_text = ""
        if analysis and analysis.trends:
            trend_text = "已知趋势:\n" + "\n".join(
                f"- {t.name}: {t.description}"
                for t in analysis.trends
            )
        user = (
            f"请为"{topic}"行业报告撰写关键趋势章节（500-800字）。\n"
            f"{trend_text}\n"
            "详细展开最重要的3-5个趋势，每个附具体案例或数据。\n\n"
            f"研报资料：\n{ctx[:4000]}"
        )
        try:
            content = await self.llm.generate(
                WRITER_SYSTEM, user, max_tokens=2048
            )
            return ReportSection(heading="关键趋势", level=1, content=content)
        except Exception as e:
            self.logger.error("Key trends section failed: %s", e)
            return ReportSection(heading="关键趋势", level=1, content="")

    async def _write_risks_opportunities(
        self,
        topic: str,
        ctx: str,
        analysis: Optional[AnalysisResult],
    ) -> ReportSection:
        ro_text = ""
        if analysis and analysis.risks_opportunities:
            ro_text = "已知风险与机遇:\n" + "\n".join(
                f"- [{r.category}] {r.name}: {r.description}"
                for r in analysis.risks_opportunities
            )
        user = (
            f"请为"{topic}"行业报告撰写风险与机遇章节（400-600字）。\n"
            f"{ro_text}\n"
            "分别列出3-5个主要风险和3-5个主要机遇，每个附简要分析。\n\n"
            f"研报资料：\n{ctx[:4000]}"
        )
        try:
            content = await self.llm.generate(
                WRITER_SYSTEM, user, max_tokens=2048
            )
            return ReportSection(
                heading="风险与机遇", level=1, content=content
            )
        except Exception as e:
            self.logger.error("Risks section failed: %s", e)
            return ReportSection(heading="风险与机遇", level=1, content="")

    async def _write_future_outlook(
        self, topic: str, ctx: str
    ) -> ReportSection:
        user = (
            f"请为"{topic}"行业报告撰写未来展望章节（400-600字）。\n"
            "包括：3-5年预测、新兴主题、可能的情境分析、"
            "对行业参与者的战略建议。\n\n"
            f"研报资料：\n{ctx[:4000]}"
        )
        try:
            content = await self.llm.generate(
                WRITER_SYSTEM, user, max_tokens=2048
            )
            return ReportSection(heading="未来展望", level=1, content=content)
        except Exception as e:
            self.logger.error("Future outlook section failed: %s", e)
            return ReportSection(heading="未来展望", level=1, content="")
