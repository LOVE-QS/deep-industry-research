"""Abstract search engine interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from src.models.schemas import SearchResult


class SearchEngine(ABC):
    @abstractmethod
    async def search(self, query: str, num_results: int = 5) -> list[SearchResult]:
        ...

    @abstractmethod
    async def fetch_page(self, url: str, timeout: int = 15) -> Optional[str]:
        ...
