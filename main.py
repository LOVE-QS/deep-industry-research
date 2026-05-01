#!/usr/bin/env python3
"""
Deep Industry Research Report Automation System.

Multi-agent system for automated industry research report generation.

Usage:
    python main.py --topic "新能源汽车" --depth deep
    python main.py --topic "AI in Healthcare" --depth standard --format md docx
    python main.py --topic "Fintech 2025" --depth quick --output-dir ./my_reports
"""

import argparse
import asyncio
import sys
import os
from pathlib import Path

# Ensure src is on the path
sys.path.insert(0, str(Path(__file__).parent))

from src.config.settings import from_yaml_and_cli
from src.orchestrator.pipeline import ResearchPipeline, PipelineError
from src.report.generator import MarkdownGenerator
from src.report.word_export import WordExporter
from src.report.pdf_export import PDFExporter


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deep Industry Research Report Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --topic "新能源汽车" --depth deep
  python main.py --topic "AI医疗" --depth standard --format md docx
  python main.py --topic "半导体产业" --depth quick
  python main.py --topic "量子计算" --depth deep --output-dir ./my_reports
        """,
    )
    parser.add_argument(
        "--topic", "-t",
        required=True,
        help="Industry or topic to research",
    )
    parser.add_argument(
        "--depth", "-d",
        choices=["quick", "standard", "deep"],
        default="standard",
        help="Research depth: quick (~2 min), standard (~5 min), deep (~10 min)",
    )
    parser.add_argument(
        "--config", "-c",
        type=Path,
        default=None,
        help="Path to configuration YAML file (default: config.yaml)",
    )
    parser.add_argument(
        "--output-dir", "-o",
        type=Path,
        default=None,
        help="Output directory for generated reports",
    )
    parser.add_argument(
        "--format", "-f",
        nargs="+",
        choices=["md", "markdown", "docx", "word", "pdf"],
        default=None,
        help="Output formats (overrides config.yaml)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Override LLM model",
    )
    return parser.parse_args()


async def main_async():
    args = parse_args()

    # 1. Load config
    config_path = args.config or Path(__file__).parent / "config.yaml"
    if not config_path.exists():
        print(f"[ERROR] Config file not found: {config_path}")
        sys.exit(1)

    settings = from_yaml_and_cli(config_path, args)

    # 2. Resolve output directory
    output_dir = Path(
        args.output_dir or settings.report.output_dir
    ).resolve()
    output_dir = Path(
        str(output_dir).replace("C:\\d\\", "D:\\").replace("C:/d/", "D:/")
    )
    settings.report.output_dir = str(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 3. Print header
    print()
    print("=" * 60)
    print("  深度行业研报自动化生成系统")
    print("=" * 60)
    print(f"  主题:   {args.topic}")
    print(f"  深度:   {args.depth}")
    print(f"  模型:   {settings.llm.model}")
    print(f"  输出:   {str(output_dir)}")
    print(f"  格式:   {', '.join(settings.report.formats)}")
    print("=" * 60)
    print()

    # 4. Run pipeline
    try:
        final_report = await ResearchPipeline(settings).run(
            args.topic, args.depth
        )
    except PipelineError as e:
        print(f"\n[ERROR] Pipeline failed: {e}", file=sys.stderr)
        print(
            "Partial results may have been saved to the output directory.",
            file=sys.stderr,
        )
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)

    # 5. Export
    print()
    for fmt in settings.report.formats:
        fmt = fmt.lower()
        try:
            if fmt in ("md", "markdown"):
                path = MarkdownGenerator().generate(final_report, output_dir)
                print(f"  [OK] Markdown: {path}")
            elif fmt in ("docx", "word"):
                path = WordExporter().export(final_report, output_dir)
                print(f"  [OK] Word:     {path}")
            elif fmt == "pdf":
                path = PDFExporter().export(final_report, output_dir)
                print(f"  [OK] PDF:      {path}")
        except Exception as e:
            print(f"  [FAIL] {fmt}: {e}")

    print()
    print("=" * 60)
    print(f"  报告生成完成! 质量评分: {final_report.quality_score:.2f}")
    print("=" * 60)
    print()


def main():
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
