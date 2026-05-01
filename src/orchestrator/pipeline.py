"""Pipeline orchestrator: sequences agents and manages data flow."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.models.schemas import (
    Settings, PipelineContext, FinalReport, SearchResult,
)
from src.llm.client import LLMClient
from src.search.duckduckgo import DuckDuckGoSearchEngine
from src.agents.research_agent import ResearchAgent
from src.agents.analysis_agent import AnalysisAgent
from src.agents.report_writer import ReportWriterAgent
from src.agents.review_agent import ReviewAgent
from src.utils.logger import setup_logger


class PipelineError(Exception):
    pass


class ResearchPipeline:
    def __init__(self, config: Settings):
        self.config = config
        self.logger = setup_logger(config.logging)
        self.llm_client = LLMClient(config.llm)
        self.search_engine = DuckDuckGoSearchEngine(
            timeout=config.search.fetch_timeout
        )
        self.agents = {}
        self._init_agents()

    def _init_agents(self):
        agents_cfg = self.config.pipeline.agents
        if agents_cfg.research:
            self.agents["research"] = ResearchAgent(
                self.llm_client, self.search_engine,
                self.config, self.logger,
            )
        if agents_cfg.analysis:
            self.agents["analysis"] = AnalysisAgent(
                self.llm_client, self.config, self.logger,
            )
        if agents_cfg.report_writer:
            self.agents["report_writer"] = ReportWriterAgent(
                self.llm_client, self.config, self.logger,
            )
        if agents_cfg.review:
            self.agents["review"] = ReviewAgent(
                self.llm_client, self.config, self.logger,
            )

    async def run(self, topic: str, depth: str) -> FinalReport:
        context = PipelineContext(
            topic=topic,
            depth=depth,
            config=self.config,
        )

        agent_order = ["research", "analysis", "report_writer", "review"]

        for agent_name in agent_order:
            if agent_name not in self.agents:
                continue

            agent = self.agents[agent_name]
            self.logger.info("=" * 50)
            self.logger.info("Stage: %s - Starting", agent_name)

            try:
                context = await agent.execute(context)
                self.logger.info("Stage: %s - Completed", agent_name)
                self._save_checkpoint(context, agent_name)
            except Exception as e:
                self.logger.error(
                    "Stage: %s - Failed: %s", agent_name, e
                )
                context.errors.append(f"{agent_name}: {str(e)}")
                if agent_name == "research":
                    raise PipelineError(
                        "Critical failure in research stage"
                    ) from e
                self.logger.warning(
                    "Proceeding without %s results", agent_name
                )

        if not context.final_report:
            if context.draft_report:
                from src.models.schemas import FinalReport as FR
                context.final_report = FR(
                    topic=context.topic,
                    title=context.draft_report.title,
                    sections=context.draft_report.sections,
                    sources=context.draft_report.sources,
                    metadata=context.draft_report.metadata,
                    quality_score=0.5,
                )
            else:
                raise PipelineError("No report content generated")

        return context.final_report

    def _save_checkpoint(
        self, context: PipelineContext, stage: str
    ):
        try:
            output_dir = Path(self.config.report.output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            cp = {
                "topic": context.topic,
                "depth": context.depth,
                "stage": stage,
                "timestamp": datetime.now().isoformat(),
                "errors": context.errors,
            }
            if context.research_data:
                cp["research_data"] = {
                    "raw_synthesis": context.research_data.raw_synthesis[:2000],
                    "sources_count": len(context.research_data.sources_cited),
                    "results_count": len(context.research_data.search_results),
                }
            cp_path = output_dir / f"checkpoint_{stage}.json"
            cp_path.write_text(
                json.dumps(cp, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            self.logger.debug("Checkpoint save failed: %s", e)
