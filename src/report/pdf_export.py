"""PDF export (optional). Requires weasyprint or libreoffice."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path

from src.models.schemas import FinalReport

logger = logging.getLogger(__name__)


class PDFExporter:
    def export(self, report: FinalReport, output_dir: Path) -> Path:
        safe_topic = re.sub(r'[<>:"/\\|?*]', '_', report.topic)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_topic}_{timestamp}.pdf"
        filepath = output_dir / filename

        try:
            import markdown as mdlib
        except ImportError:
            logger.warning(
                "markdown library not available, PDF export cannot run"
            )
            return filepath

        html_content = self._md_to_html(report)
        html_path = output_dir / f"{safe_topic}_{timestamp}.html"
        html_path.write_text(html_content, encoding="utf-8")

        try:
            from weasyprint import HTML
            HTML(string=html_content).write_pdf(str(filepath))
            logger.info("PDF exported: %s", filepath)
        except ImportError:
            logger.warning(
                "weasyprint not installed, PDF export unavailable. "
                "Install weasyprint or use libreoffice headless."
            )
        except Exception as e:
            logger.warning("PDF export failed: %s", e)

        return filepath

    def _md_to_html(self, report: FinalReport) -> str:
        parts = [
            "<!DOCTYPE html>",
            '<html lang="zh-CN">',
            "<head>",
            '<meta charset="utf-8">',
            f"<title>{report.title}</title>",
            "<style>",
            "body { font-family: 'Microsoft YaHei', sans-serif; "
            "max-width: 800px; margin: 40px auto; line-height: 1.8; "
            "color: #333; }",
            "h1, h2, h3 { color: #1a1a1a; }",
            "h1 { border-bottom: 2px solid #333; padding-bottom: 8px; }",
            "h2 { border-bottom: 1px solid #ccc; padding-bottom: 6px; }",
            "p { margin: 12px 0; }",
            ".sources { font-size: 12px; color: #666; }",
            ".metadata { font-size: 12px; color: #999; "
            "border-top: 1px solid #ccc; margin-top: 30px; }",
            "</style>",
            "</head>",
            "<body>",
            f"<h1>{report.title}</h1>",
        ]

        for section in report.sections:
            if not section.content:
                continue
            h_level = min(section.level + 1, 6)
            parts.append(f"<h{h_level}>{section.heading}</h{h_level}>")
            for para in section.content.split("\n\n"):
                para = para.strip()
                if not para:
                    continue
                if para.startswith("- "):
                    parts.append("<ul>")
                    for item in para.split("\n"):
                        item = item.strip().lstrip("- ")
                        parts.append(f"<li>{item}</li>")
                    parts.append("</ul>")
                else:
                    # Simple markdown -> HTML
                    para = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>',
                                  para)
                    para = re.sub(r'\*(.*?)\*', r'<em>\1</em>', para)
                    parts.append(f"<p>{para}</p>")

        if report.sources:
            parts.append('<div class="sources"><h2>数据来源</h2><ol>')
            for source in report.sources:
                parts.append(f'<li><a href="{source}">{source}</a></li>')
            parts.append("</ol></div>")

        parts.append(
            f'<div class="metadata">'
            f'<p>报告生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>'
            f'<p>质量评分: {report.quality_score:.2f}</p>'
            f'</div>'
        )
        parts.append("</body></html>")

        return "\n".join(parts)
