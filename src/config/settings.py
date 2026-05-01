"""Configuration management: YAML loading + CLI override + validation."""

from __future__ import annotations

import os
import argparse
from pathlib import Path
from typing import Optional

import yaml

from src.models.schemas import (
    Settings, LLMConfig, SearchConfig, PipelineConfig, PipelineAgentsConfig,
    ReportConfig, LoggingConfig, DepthPreset
)


def _load_yaml(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _merge_depth_preset(raw: dict, depth: str) -> dict:
    presets = raw.get("depth_presets", {})
    preset = presets.get(depth, {})
    if preset:
        raw.setdefault("pipeline", {})
        for key in ("search_queries", "report_max_sections", "review_rounds"):
            if key in preset:
                raw["pipeline"][key] = preset[key]
    return raw


def _resolve_api_key(env_var: str) -> str:
    return os.environ.get(env_var, "")


def from_yaml_and_cli(config_path: Path, cli_args: argparse.Namespace) -> Settings:
    raw = _load_yaml(config_path)
    depth = cli_args.depth or "standard"
    raw = _merge_depth_preset(raw, depth)

    # LLM
    llm_raw = raw.get("llm", {})
    api_key_env = cli_args.api_key_env or llm_raw.get("api_key_env", "DEEPSEEK_API_KEY")
    llm = LLMConfig(
        provider=llm_raw.get("provider", "deepseek"),
        model=cli_args.model or llm_raw.get("model", "deepseek-chat"),
        api_key_env=api_key_env,
        base_url=llm_raw.get("base_url", "https://api.deepseek.com"),
        temperature=float(llm_raw.get("temperature", 0.3)),
        max_tokens=int(llm_raw.get("max_tokens", 8192)),
        request_timeout=int(llm_raw.get("request_timeout", 120)),
        resolved_api_key=_resolve_api_key(api_key_env),
    )

    # Search
    search_raw = raw.get("search", {})
    search = SearchConfig(
        engine=cli_args.search_engine or search_raw.get("engine", "duckduckgo"),
        serpapi_key_env=search_raw.get("serpapi_key_env", "SERPAPI_API_KEY"),
        max_results_per_query=int(
            cli_args.max_results or search_raw.get("max_results_per_query", 5)
        ),
        fetch_page_content=search_raw.get("fetch_page_content", True),
        fetch_timeout=int(search_raw.get("fetch_timeout", 15)),
    )

    # Pipeline
    pipeline_raw = raw.get("pipeline", {})
    agents_raw = pipeline_raw.get("agents", {})
    pipeline = PipelineConfig(
        agents=PipelineAgentsConfig(
            research=agents_raw.get("research", True),
            analysis=agents_raw.get("analysis", True),
            report_writer=agents_raw.get("report_writer", True),
            review=agents_raw.get("review", True),
        ),
        parallel_searches=int(pipeline_raw.get("parallel_searches", 3)),
    )

    # Depth preset values (already merged into pipeline_raw above)
    depth_preset = DepthPreset(
        search_queries=int(pipeline_raw.get("search_queries", 6)),
        report_max_sections=int(pipeline_raw.get("report_max_sections", 8)),
        review_rounds=int(pipeline_raw.get("review_rounds", 2)),
    )

    # Report
    report_raw = raw.get("report", {})
    output_dir = cli_args.output_dir or report_raw.get("output_dir", "./reports")
    formats = cli_args.format or report_raw.get("formats", ["markdown", "docx"])
    formats = [f.lower() for f in formats]
    report = ReportConfig(
        output_dir=str(output_dir),
        formats=formats,
        include_toc=report_raw.get("include_toc", True),
        include_sources=report_raw.get("include_sources", True),
        language=report_raw.get("language", "zh-CN"),
    )

    # Logging
    log_raw = raw.get("logging", {})
    logging = LoggingConfig(
        level=log_raw.get("level", "INFO"),
        file=log_raw.get("file", "research.log"),
        format=log_raw.get("format", "rich"),
    )

    return Settings(
        llm=llm,
        search=search,
        pipeline=pipeline,
        depth_preset=depth_preset,
        report=report,
        logging=logging,
    )
