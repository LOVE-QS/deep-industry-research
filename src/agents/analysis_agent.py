"""Analysis Agent: market metrics, competitor profiling, trends, SWOT, risks."""

from __future__ import annotations

import json
import logging
from typing import Optional

from src.models.schemas import (
    PipelineContext, AnalysisResult, MarketMetrics, Competitor, Trend,
    RiskOpportunity, Settings,
)
from src.llm.client import LLMClient
from src.agents.base import BaseAgent

STRUCTURED_OUTPUT_HINT = """请以严格的JSON格式返回结果。只输出JSON，不要包含其他文字。"""


class AnalysisAgent(BaseAgent):
    def __init__(
        self,
        llm_client: LLMClient,
        config: Settings,
        logger: Optional[logging.Logger] = None,
    ):
        super().__init__(llm_client, config, logger)

    async def execute(self, context: PipelineContext) -> PipelineContext:
        context.stage = "analysis"
        self._log_stage("开始分析", context.topic)

        research_data = context.research_data
        if not research_data:
            self.logger.error("No research data available for analysis")
            context.errors.append("analysis: no research data")
            return context

        research_text = self._build_research_text(research_data)
        result = AnalysisResult(topic=context.topic)

        result.market_metrics = await self._extract_market_metrics(
            research_data.topic, research_text)
        result.competitors = await self._profile_competitors(
            research_data.topic, research_text)
        result.trends = await self._identify_trends(
            research_data.topic, research_text)
        result.risks_opportunities = await self._assess_risks(
            research_data.topic, research_text)
        result.swot_summary = await self._swot_narrative(
            research_data.topic, research_text)
        result.key_insights = await self._distill_insights(
            research_data.topic, research_text)
        result.data_gaps = await self._identify_gaps(
            research_data.topic, research_text)

        context.analysis_result = result
        self._log_stage("分析完成",
                        f"{len(result.competitors)} competitors, "
                        f"{len(result.trends)} trends")
        return context

    def _build_research_text(self, research_data) -> str:
        parts = [research_data.raw_synthesis]
        for r in research_data.search_results[:20]:
            content = r.fetched_content or r.snippet
            parts.append(f"来源: {r.title}\n{content[:1000]}")
        return "\n\n---\n\n".join(parts)

    async def _extract_market_metrics(
        self, topic: str, research_text: str
    ) -> Optional[MarketMetrics]:
        system = (
            "你是一个市场数据分析专家。请从研究材料中提取量化的市场数据。"
            "如果数据不存在，相应字段设为null。"
        )
        user = (
            f"请从以下关于"{topic}"的研究材料中提取市场数据，返回JSON格式：\n"
            '{{"market_size_current": "当前市场规模（含年份）", '
            '"market_size_forecast": "预测市场规模（含年份）", '
            '"cagr": "年复合增长率", "year_current": 数字, '
            '"year_forecast": 数字, "source": "数据来源"}}\n\n'
            f"{research_text[:6000]}"
        )
        try:
            resp = await self.llm.generate_structured(
                system, user, STRUCTURED_OUTPUT_HINT, max_tokens=1024
            )
            data = self._parse_json(resp)
            return MarketMetrics(**data) if data else None
        except Exception as e:
            self.logger.warning("Market metrics extraction failed: %s", e)
            return None

    async def _profile_competitors(
        self, topic: str, research_text: str
    ) -> list[Competitor]:
        system = "你是一个竞争分析专家。请识别并分析主要竞争企业。"
        user = (
            f"请分析"{topic}"领域的主要竞争企业（5-8家），返回JSON列表：\n"
            '[{"name": "企业名", "market_share": "市场份额估计", '
            '"strengths": ["优势1"], "weaknesses": ["劣势1"], '
            '"recent_developments": ["近期动态"]}]\n\n'
            f"{research_text[:6000]}"
        )
        try:
            resp = await self.llm.generate_structured(
                system, user, STRUCTURED_OUTPUT_HINT, max_tokens=4096
            )
            data = self._parse_json(resp)
            if isinstance(data, list):
                return [Competitor(**c) for c in data if isinstance(c, dict)]
            return []
        except Exception as e:
            self.logger.warning("Competitor profiling failed: %s", e)
            return []

    async def _identify_trends(
        self, topic: str, research_text: str
    ) -> list[Trend]:
        system = "你是一个行业趋势分析专家。"
        user = (
            f"请识别"{topic}"领域的5-10个关键趋势，返回JSON列表：\n"
            '[{"name": "趋势名", "description": "描述", '
            '"impact_level": "high/medium/low", '
            '"timeframe": "short-term/medium-term/long-term", '
            '"sources": ["来源"]}]\n\n'
            f"{research_text[:6000]}"
        )
        try:
            resp = await self.llm.generate_structured(
                system, user, STRUCTURED_OUTPUT_HINT, max_tokens=4096
            )
            data = self._parse_json(resp)
            if isinstance(data, list):
                return [Trend(**t) for t in data if isinstance(t, dict)]
            return []
        except Exception as e:
            self.logger.warning("Trend identification failed: %s", e)
            return []

    async def _assess_risks(
        self, topic: str, research_text: str
    ) -> list[RiskOpportunity]:
        system = "你是一个行业风险评估专家。"
        user = (
            f"请分析"{topic}"领域的风险和机遇（各5-8个），返回JSON列表：\n"
            '[{"category": "risk/opportunity", "name": "名称", '
            '"description": "描述", "likelihood": "high/medium/low", '
            '"impact": "high/medium/low", '
            '"mitigation_strategy": "应对策略"}]\n\n'
            f"{research_text[:6000]}"
        )
        try:
            resp = await self.llm.generate_structured(
                system, user, STRUCTURED_OUTPUT_HINT, max_tokens=4096
            )
            data = self._parse_json(resp)
            if isinstance(data, list):
                return [RiskOpportunity(**r) for r in data if isinstance(r, dict)]
            return []
        except Exception as e:
            self.logger.warning("Risk assessment failed: %s", e)
            return []

    async def _swot_narrative(
        self, topic: str, research_text: str
    ) -> str:
        system = "你是一个战略分析专家。请撰写SWOT分析综述。"
        user = (
            f"请基于研究材料，为"{topic}"行业撰写一段SWOT分析综述（300-500字）：\n\n"
            f"{research_text[:4000]}"
        )
        try:
            return await self.llm.generate(system, user, max_tokens=2048)
        except Exception as e:
            self.logger.warning("SWOT narrative failed: %s", e)
            return ""

    async def _distill_insights(
        self, topic: str, research_text: str
    ) -> list[str]:
        system = "你是一个行业洞察分析专家。请提炼关键洞察。"
        user = (
            f"请从"{topic}"研究材料中提炼5-10个最重要的洞察发现，每条一句话，"
            f"返回JSON列表：\n"
            f'["洞察1", "洞察2", ...]\n\n'
            f"{research_text[:5000]}"
        )
        try:
            resp = await self.llm.generate_structured(
                system, user, STRUCTURED_OUTPUT_HINT, max_tokens=2048
            )
            data = self._parse_json(resp)
            if isinstance(data, list):
                return [str(item) for item in data]
            return []
        except Exception as e:
            self.logger.warning("Insight distillation failed: %s", e)
            return []

    async def _identify_gaps(
        self, topic: str, research_text: str
    ) -> list[str]:
        system = "你是一个研究质量控制专家。"
        user = (
            f"请识别"{topic}"研究材料中存在的信息缺口或数据矛盾，返回JSON列表：\n"
            f'["缺口描述1", "缺口描述2", ...]\n\n'
            f"{research_text[:4000]}"
        )
        try:
            resp = await self.llm.generate_structured(
                system, user, STRUCTURED_OUTPUT_HINT, max_tokens=1024
            )
            data = self._parse_json(resp)
            if isinstance(data, list):
                return [str(item) for item in data]
            return []
        except Exception as e:
            self.logger.warning("Gap identification failed: %s", e)
            return []

    def _parse_json(self, text: str) -> Optional[dict | list]:
        text = text.strip()
        # Try direct parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        # Try extracting from markdown code blocks
        import re
        m = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
        if m:
            try:
                return json.loads(m.group(1).strip())
            except json.JSONDecodeError:
                pass
        # Try finding first { or [ and last } or ]
        try:
            start = min(
                i for i in (text.find("{"), text.find("[")) if i >= 0
            )
            end = max(
                i for i in (text.rfind("}"), text.rfind("]")) if i >= 0
            )
            if start >= 0 and end > start:
                return json.loads(text[start:end + 1])
        except (ValueError, json.JSONDecodeError):
            pass
        return None
