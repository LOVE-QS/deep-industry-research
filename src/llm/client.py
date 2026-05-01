"""LLM Client wrapping Anthropic SDK for provider-agnostic usage."""

from __future__ import annotations

import re
from typing import Optional

from anthropic import AsyncAnthropic

from src.models.schemas import LLMConfig
from src.utils.retry import async_retry_all


class LLMClient:
    def __init__(self, config: LLMConfig):
        self.config = config
        self._client = AsyncAnthropic(
            api_key=config.resolved_api_key,
            base_url=config.base_url,
            timeout=float(config.request_timeout),
        )

    @async_retry_all
    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        response = await self._client.messages.create(
            model=self.config.model,
            max_tokens=max_tokens or self.config.max_tokens,
            temperature=temperature or self.config.temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        text = ""
        for block in response.content:
            if hasattr(block, "text"):
                text += block.text
        return text.strip()

    @async_retry_all
    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_format_hint: str = "",
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        full_system = system_prompt
        if output_format_hint:
            full_system += f"\n\n{output_format_hint}"
        return await self.generate(
            full_system, user_prompt, max_tokens=max_tokens, temperature=temperature
        )
