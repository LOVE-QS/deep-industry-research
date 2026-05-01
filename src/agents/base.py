"""Base agent class shared by all specialized agents."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from src.models.schemas import PipelineContext, Settings
from src.llm.client import LLMClient

BUILTIN_PROMPTS_DIR = Path(__file__).parent / "_prompts"


class BaseAgent(ABC):
    def __init__(
        self,
        llm_client: LLMClient,
        config: Settings,
        logger: Optional[logging.Logger] = None,
    ):
        self.llm = llm_client
        self.config = config
        self.logger = logger or logging.getLogger(self.__class__.__name__)

    @abstractmethod
    async def execute(self, context: PipelineContext) -> PipelineContext:
        ...

    def _load_prompt(
        self,
        category: str,
        name: str,
        default_system: str = "",
        default_user: str = "",
    ) -> tuple[str, str]:
        custom_dir = None
        if hasattr(self.config, 'report') and hasattr(self.config.report, 'language'):
            pass  # uses defaults

        system_path = BUILTIN_PROMPTS_DIR / category / f"{name}.system.txt"
        user_path = BUILTIN_PROMPTS_DIR / category / f"{name}.user.txt"

        system = default_system
        user = default_user

        if system_path.exists():
            system = system_path.read_text(encoding="utf-8").strip()
        if user_path.exists():
            user = user_path.read_text(encoding="utf-8").strip()

        return system, user

    def _log_stage(self, stage: str, detail: str = ""):
        self.logger.info("[%s] %s%s", self.__class__.__name__, stage,
                          f" - {detail}" if detail else "")
