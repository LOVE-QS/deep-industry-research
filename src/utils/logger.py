"""Structured logging setup."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional

from src.models.schemas import LoggingConfig


def setup_logger(config: LoggingConfig, name: str = "research") -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, config.level.upper(), logging.INFO))

    if logger.handlers:
        return logger

    # File handler
    fh = logging.FileHandler(config.file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh_fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    )
    fh.setFormatter(fh_fmt)
    logger.addHandler(fh)

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(getattr(logging, config.level.upper(), logging.INFO))

    if config.format == "rich":
        try:
            from rich.logging import RichHandler

            rh = RichHandler(rich_tracebacks=True, show_time=False)
            logger.addHandler(rh)
            return logger
        except ImportError:
            pass

    ch_fmt = logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s")
    ch.setFormatter(ch_fmt)
    logger.addHandler(ch)

    return logger


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
