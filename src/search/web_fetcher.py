"""Web page content fetcher with HTML-to-text extraction."""

from __future__ import annotations

import logging
from typing import Optional

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class WebFetcher:
    def __init__(self, timeout: int = 15):
        self.timeout = timeout

    async def fetch(self, url: str, timeout: Optional[int] = None) -> Optional[str]:
        timeout_val = timeout or self.timeout
        try:
            async with httpx.AsyncClient(timeout=float(timeout_val)) as client:
                resp = await client.get(
                    url,
                    headers={"User-Agent": USER_AGENT},
                    follow_redirects=True,
                )
                if resp.status_code != 200:
                    logger.debug("HTTP %d for %s", resp.status_code, url)
                    return None
                return self._extract_text(resp.text)
        except Exception as e:
            logger.debug("Failed to fetch %s: %s", url, e)
            return None

    def _extract_text(self, html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        joined = "\n".join(lines)
        if len(joined) > 32000:
            joined = joined[:32000] + "\n\n[... truncated ...]"
        return joined
