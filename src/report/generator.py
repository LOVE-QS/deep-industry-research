"""Markdown report generator."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re

from src.models.schemas import FinalReport, ReportSection


class MarkdownGenerator:
    def generate(self, report: FinalReport, output_dir: Path) -> Path:
        safe_topic = re.sub(r'[<>:"/\\|?*]', '_', report.topic)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_topic}_{timestamp}.md"
        filepath = output_dir / filename

        lines = []
        # Front matter
        lines.append("---")
        lines.append(f"title: \"{report.title}\"")
        lines.append(f"topic: \"{report.topic}\"")
        lines.append(f"date: {datetime.now().strftime('%Y-%m-%d')}")
        lines.append(f"quality_score: {report.quality_score:.2f}")
        lines.append(f"sources_count: {len(report.sources)}")
        lines.append("---")
        lines.append("")

        # Title
        lines.append(f"# {report.title}")
        lines.append("")

        # Table of Contents
        lines.append("## 目录")
        lines.append("")
        for section in report.sections:
            if section.content:
                indent = "  " * (section.level - 1)
                anchor = section.heading.replace(" ", "-")
                lines.append(f"{indent}- [{section.heading}](#{anchor})")
        lines.append("")

        # Sections
        for section in report.sections:
            if not section.content:
                continue
            prefix = "#" * (section.level + 1)
            lines.append(f"{prefix} {section.heading}")
            lines.append("")
            lines.append(section.content)
            lines.append("")

        # Sources
        if report.sources:
            lines.append("## 数据来源")
            lines.append("")
            for i, source in enumerate(report.sources, 1):
                lines.append(f"{i}. [{source}]({source})")
            lines.append("")

        # Metadata footer
        lines.append("---")
        lines.append("")
        lines.append(f"*报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")
        lines.append(f"*质量评分: {report.quality_score:.2f}*")
        if report.metadata:
            for k, v in report.metadata.items():
                lines.append(f"*{k}: {v}*")

        content = "\n".join(lines)
        filepath.write_text(content, encoding="utf-8")
        return filepath
