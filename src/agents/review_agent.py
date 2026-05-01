"""Review Agent: quality check, fact-checking, revision, scoring."""

from __future__ import annotations

import json
import logging
from typing import Optional

from src.models.schemas import (
    PipelineContext, ReviewFeedback, FinalReport, ReportSection, Settings,
)
from src.llm.client import LLMClient
from src.agents.base import BaseAgent


EVALUATE_SYSTEM = """你是一位资深报告审校专家。请严格审视报告章节的质量。

评估维度：
1. 事实准确性：内容是否与研究资料一致
2. 完整性：是否覆盖了应有的分析角度
3. 清晰度：表述是否准确易懂
4. 结构性：逻辑是否连贯，层次是否分明

返回JSON格式的审校意见列表。"""

REVISE_SYSTEM = """你是一位资深报告编辑。请根据审校意见修改报告章节。
保持原风格，只修改有问题的地方，不要重写整个章节。"""

SCORE_SYSTEM = """你是一位报告质量评估专家。请根据以下标准评分（0.0-1.0）：

- 0.9-1.0: 优秀，可发表级别
- 0.7-0.89: 良好，需少量修改
- 0.5-0.69: 一般，需要较多修改
- 0.0-0.49: 不合格，需要重写

考虑：数据支撑度、分析深度、逻辑结构、语言表达、可操作性
只返回一个数字（如 0.85），不要其他内容。"""


class ReviewAgent(BaseAgent):
    def __init__(
        self,
        llm_client: LLMClient,
        config: Settings,
        logger: Optional[logging.Logger] = None,
    ):
        super().__init__(llm_client, config, logger)
        self.review_rounds = config.depth_preset.review_rounds

    async def execute(self, context: PipelineContext) -> PipelineContext:
        context.stage = "review"
        self._log_stage("开始审校",
                        f"max {self.review_rounds} rounds")

        draft = context.draft_report
        if not draft or not draft.sections:
            self.logger.warning("No draft to review")
            context.errors.append("review: no draft report")
            return context

        research_text = self._get_research_text(context)
        all_feedback = []
        current_sections = draft.sections

        for round_num in range(1, self.review_rounds + 1):
            self._log_stage(f"审校轮次 {round_num}/{self.review_rounds}")

            # 1. Evaluate each section
            round_feedback = await self._evaluate_sections(
                current_sections, research_text
            )
            all_feedback.extend(round_feedback)

            # 2. If critical/major issues, revise
            critical = [
                f for f in round_feedback
                if f.severity in ("critical", "major")
            ]
            if critical:
                self.logger.info("Found %d major/critical issues, revising",
                                 len(critical))
                current_sections = await self._apply_revisions(
                    current_sections, critical, research_text
                )
            else:
                self.logger.info("No major issues, review complete")
                break

        # 3. Quality scoring
        quality_score = await self._score_report(current_sections)

        context.final_report = FinalReport(
            topic=context.topic,
            title=draft.title,
            sections=current_sections,
            sources=draft.sources,
            metadata=draft.metadata,
            review_history=all_feedback,
            quality_score=quality_score,
        )
        self._log_stage("审校完成",
                        f"score={quality_score:.2f}, "
                        f"{len(all_feedback)} feedback items")
        return context

    def _get_research_text(self, context: PipelineContext) -> str:
        if context.research_data:
            return context.research_data.raw_synthesis
        return ""

    async def _evaluate_sections(
        self,
        sections: list[ReportSection],
        research_text: str,
    ) -> list[ReviewFeedback]:
        feedback_items = []
        for section in sections:
            if not section.content:
                continue
            user = (
                f"请评估以下报告章节，返回JSON列表：\n"
                f'[{{"section_heading": "{section.heading}", '
                f'"issue_type": "factual_error|completeness|clarity|structure", '
                f'"severity": "critical|major|minor", '
                f'"description": "问题描述", '
                f'"suggestion": "修改建议"}}]\n\n'
                f"章节标题: {section.heading}\n"
                f"章节内容:\n{section.content[:3000]}\n\n"
                f"参考资料（用于核实）:\n{research_text[:2000]}"
            )
            try:
                resp = await self.llm.generate_structured(
                    EVALUATE_SYSTEM, user,
                    "请以严格的JSON列表格式返回审校意见。",
                    max_tokens=2048,
                )
                data = self._parse_json(resp)
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            feedback_items.append(
                                ReviewFeedback(
                                    section_heading=item.get("section_heading",
                                                              section.heading),
                                    issue_type=item.get("issue_type", ""),
                                    severity=item.get("severity", "minor"),
                                    description=item.get("description", ""),
                                    suggestion=item.get("suggestion", ""),
                                )
                            )
            except Exception as e:
                self.logger.warning(
                    "Section evaluation failed for '%s': %s",
                    section.heading, e,
                )

        issues_str = ", ".join(
            f"{f.section_heading}:{f.severity}" for f in feedback_items
        )
        self.logger.info("Evaluation found %d issues: [%s]",
                         len(feedback_items), issues_str)
        return feedback_items

    async def _apply_revisions(
        self,
        sections: list[ReportSection],
        feedback: list[ReviewFeedback],
        research_text: str,
    ) -> list[ReportSection]:
        # Group feedback by section heading
        by_heading = {}
        for f in feedback:
            by_heading.setdefault(f.section_heading, []).append(f)

        revised = []
        for section in sections:
            section_feedback = by_heading.get(section.heading, [])
            if not section_feedback:
                revised.append(section)
                continue

            feedback_text = "\n".join(
                f"- [{f.severity}] {f.description}\n  建议: {f.suggestion}"
                for f in section_feedback
            )
            user = (
                f"请根据以下审校意见修改报告章节，输出修改后的完整章节：\n\n"
                f"审校意见:\n{feedback_text}\n\n"
                f"原标题: {section.heading}\n"
                f"原内容:\n{section.content[:3000]}\n\n"
                f"参考资料:\n{research_text[:1500]}"
            )
            try:
                new_content = await self.llm.generate(
                    REVISE_SYSTEM, user, max_tokens=2048
                )
                revised.append(ReportSection(
                    heading=section.heading,
                    level=section.level,
                    content=new_content,
                    subsections=section.subsections,
                ))
            except Exception as e:
                self.logger.warning(
                    "Revision failed for '%s': %s", section.heading, e
                )
                revised.append(section)

        return revised

    async def _score_report(
        self, sections: list[ReportSection]
    ) -> float:
        combined = "\n\n".join(
            f"## {s.heading}\n{s.content[:500]}"
            for s in sections if s.content
        )
        user = (
            f"请为以下报告打分（0.0-1.0），只返回数字：\n\n{combined[:4000]}"
        )
        try:
            resp = await self.llm.generate(
                SCORE_SYSTEM, user, max_tokens=64
            )
            # Extract number from response
            import re
            m = re.search(r'(\d+\.?\d*)', resp)
            if m:
                return float(m.group(1))
            return 0.75
        except Exception as e:
            self.logger.warning("Scoring failed: %s", e)
            return 0.7

    def _parse_json(self, text: str):
        import re
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        m = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
        if m:
            try:
                return json.loads(m.group(1).strip())
            except json.JSONDecodeError:
                pass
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
