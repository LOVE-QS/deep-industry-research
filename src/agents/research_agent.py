"""Research Agent: query generation, search execution, synthesis."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Optional

from src.models.schemas import (
    PipelineContext, ResearchData, SearchResult, Settings,
)
from src.llm.client import LLMClient
from src.search.base import SearchEngine
from src.agents.base import BaseAgent

QUERY_GEN_SYSTEM = """你是一个顶尖的市场研究搜索策略专家。你的任务是为给定的行业/主题生成多样化的搜索关键词。

要求：
1. 涵盖不同角度：市场规模、竞争格局、技术趋势、政策法规、龙头企业、新闻动态
2. 每条关键词应该是具体、可搜索的短语
3. 避免过于宽泛的词语，要能检索到有价值的数据
4. 关键词语言应与主题一致"""

QUERY_GEN_USER = """请为以下行业研究生成 {num_queries} 个搜索关键词，每行一个，不要编号：

行业/主题：{topic}"""

SYNTHESIS_SYSTEM = """你是一个资深行业研究分析师。请根据提供的搜索结果，对该行业进行全面综合。"""

SYNTHESIS_USER = """请综合分析以下关于"{topic}"的{result_count}条搜索结果，生成一份结构化的研究成果摘要。

要求包括以下内容：
1. **关键发现**：最重要的数据和事实
2. **市场数据**：任何提到的市场规模、增长率、预测数据
3. **主要参与方**：提及的公司、机构及其动态
4. **趋势与变化**：行业正在经历的重要变化
5. **数据质量说明**：哪些信息存在矛盾或不够确定

搜索结果：
{search_results_text}

请用中文撰写，控制在1500-2500字。"""


class ResearchAgent(BaseAgent):
    def __init__(
        self,
        llm_client: LLMClient,
        search_engine: SearchEngine,
        config: Settings,
        logger: Optional[logging.Logger] = None,
    ):
        super().__init__(llm_client, config, logger)
        self.search_engine = search_engine
        self.parallel = config.pipeline.parallel_searches
        self.num_queries = config.depth_preset.search_queries

    async def execute(self, context: PipelineContext) -> PipelineContext:
        context.stage = "research"
        self._log_stage("开始研究", context.topic)

        # 1. Generate search queries
        queries = await self._generate_queries(context.topic)
        if not queries:
            return await self._fallback_llm_only(context)

        context.research_data = ResearchData(
            topic=context.topic,
            research_queries_used=queries,
            timestamp=datetime.now().isoformat(),
        )

        # 2. Execute searches concurrently
        all_results = await self._execute_searches(queries)

        # 3. Fetch page content for top results
        if self.config.search.fetch_page_content:
            await self._fetch_content(all_results)

        context.research_data.search_results = all_results
        context.research_data.sources_cited = list(set(
            r.url for r in all_results if r.url
        ))

        # 4. Synthesize
        if all_results:
            synthesis = await self._synthesize(context.topic, all_results)
            context.research_data.raw_synthesis = synthesis

        self._log_stage("研究完成",
                        f"{len(queries)} queries, {len(all_results)} results")
        return context

    async def _generate_queries(self, topic: str) -> list[str]:
        try:
            user_prompt = QUERY_GEN_USER.format(
                num_queries=self.num_queries, topic=topic
            )
            response = await self.llm.generate(QUERY_GEN_SYSTEM, user_prompt)
            queries = [
                line.strip().lstrip("0123456789. -")
                for line in response.splitlines()
                if line.strip()
            ]
            self.logger.debug("Generated %d search queries", len(queries))
            return queries[:self.num_queries]
        except Exception as e:
            self.logger.error("Query generation failed: %s", e)
            return []

    async def _execute_searches(self, queries: list[str]) -> list[SearchResult]:
        semaphore = asyncio.Semaphore(self.parallel)
        max_per_query = self.config.search.max_results_per_query

        async def search_one(query: str) -> list[SearchResult]:
            async with semaphore:
                self.logger.debug("Searching: %s", query)
                return await self.search_engine.search(query, max_per_query)

        tasks = [search_one(q) for q in queries]
        results_lists = await asyncio.gather(*tasks, return_exceptions=True)

        all_results = []
        for i, result in enumerate(results_lists):
            if isinstance(result, Exception):
                self.logger.warning("Search query '%s' failed: %s",
                                    queries[i], result)
            else:
                all_results.extend(result)

        return all_results

    async def _fetch_content(self, results: list[SearchResult]):
        semaphore = asyncio.Semaphore(min(5, self.parallel + 2))

        async def fetch_one(r: SearchResult):
            if r.fetched_content:
                return
            async with semaphore:
                content = await self.search_engine.fetch_page(
                    r.url, self.config.search.fetch_timeout
                )
                if content:
                    r.fetched_content = content
                    self.logger.debug("Fetched: %s (%d chars)",
                                      r.url, len(content))

        tasks = [fetch_one(r) for r in results[:len(results)]]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _synthesize(
        self, topic: str, results: list[SearchResult]
    ) -> str:
        parts = []
        for i, r in enumerate(results):
            content_summary = (
                r.fetched_content[:2000] if r.fetched_content else r.snippet
            )
            parts.append(
                f"[结果{i+1}] 标题: {r.title}\n"
                f"URL: {r.url}\n"
                f"内容: {content_summary}\n"
                f"---"
            )
        results_text = "\n".join(parts)
        user_prompt = SYNTHESIS_USER.format(
            topic=topic,
            result_count=len(results),
            search_results_text=results_text,
        )
        try:
            return await self.llm.generate(SYNTHESIS_SYSTEM, user_prompt,
                                           max_tokens=4096)
        except Exception as e:
            self.logger.error("Synthesis failed: %s", e)
            return "综合失败，请查看搜索结果原文。"

    async def _fallback_llm_only(
        self, context: PipelineContext
    ) -> PipelineContext:
        """Fall back to LLM-only research when search fails."""
        self.logger.warning("Search unavailable, using LLM-only mode")
        system = "你是一个知识渊博的行业分析师。请基于你的训练数据回答问题。"
        user = (
            f"请对"{context.topic}"行业进行全面分析。包括市场规模、主要企业、"
            f"趋势、风险等方面。请用中文回答，约2000字。"
        )
        synthesis = await self.llm.generate(system, user, max_tokens=4096)

        context.research_data = ResearchData(
            topic=context.topic,
            raw_synthesis=synthesis,
            is_llm_only=True,
            timestamp=datetime.now().isoformat(),
        )
        return context
