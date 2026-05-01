"""DuckDuckGo search engine implementation."""

from __future__ import annotations

import logging
from typing import Optional

from duckduckgo_search import DDGS

from src.models.schemas import SearchResult
from src.search.base import SearchEngine
from src.search.web_fetcher import WebFetcher

logger = logging.getLogger(__name__)


class DuckDuckGoSearchEngine(SearchEngine):
    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self._web_fetcher = WebFetcher(timeout=timeout)

    async def search(self, query: str, num_results: int = 5) -> list[SearchResult]:
        results = []
        try:
            with DDGS() as ddgs:
                for i, r in enumerate(ddgs.text(query, max_results=num_results)):
                    if i >= num_results:
                        break
                    results.append(
                        SearchResult(
                            title=r.get("title", ""),
                            url=r.get("href", ""),
                            snippet=r.get("body", ""),
                        )
                    )

        except Exception as e:
            logger.warning("DuckDuckGo search failed for query '%s': %s", query, e)
        return results

    async def fetch_page(self, url: str, timeout: int = 15) -> Optional[str]:
        return await self._web_fetcher.fetch(url, timeout=timeout)
