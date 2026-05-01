"""Word (.docx) export. Directly constructs the document from FinalReport."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt, Inches, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE

from src.models.schemas import FinalReport, ReportSection


class WordExporter:
    def export(self, report: FinalReport, output_dir: Path) -> Path:
        safe_topic = re.sub(r'[<>:"/\\|?*]', '_', report.topic)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_topic}_{timestamp}.docx"
        filepath = output_dir / filename

        doc = Document()

        # Styles
        style = doc.styles['Normal']
        style.font.name = 'Microsoft YaHei'
        style.font.size = Pt(11)
        style.paragraph_format.line_spacing = 1.5
        style.paragraph_format.space_after = Pt(6)

        # Cover page
        for _ in range(6):
            doc.add_paragraph()
        title_para = doc.add_paragraph()
        title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = title_para.add_run(report.title)
        run.font.size = Pt(26)
        run.font.bold = True

        subtitle = doc.add_paragraph()
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = subtitle.add_run(f"——{report.topic}行业深度研究报告——")
        run.font.size = Pt(14)
        run.font.color.rgb = RGBColor(100, 100, 100)

        doc.add_paragraph()
        date_para = doc.add_paragraph()
        date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = date_para.add_run(
            f"报告日期: {datetime.now().strftime('%Y年%m月%d日')}"
        )
        run.font.size = Pt(12)
        run.font.color.rgb = RGBColor(128, 128, 128)

        doc.add_page_break()

        # Table of Contents
        doc.add_heading("目录", level=1)
        for section in report.sections:
            if section.content:
                doc.add_paragraph(
                    section.heading,
                    style='List Number'
                )
        doc.add_page_break()

        # Sections
        for section in report.sections:
            if not section.content:
                continue
            doc.add_heading(section.heading, level=section.level)

            # Parse markdown content into paragraphs
            for para_text in section.content.split("\n\n"):
                para_text = para_text.strip()
                if not para_text:
                    continue

                # Handle markdown lists
                if para_text.startswith("- "):
                    for line in para_text.split("\n"):
                        line = line.strip()
                        if line.startswith("- "):
                            doc.add_paragraph(
                                line[2:], style='List Bullet'
                            )
                elif para_text.startswith("**") and "**" in para_text[2:]:
                    # Bold key insight lines
                    p = doc.add_paragraph()
                    cleaned = para_text.replace("**", "")
                    run = p.add_run(cleaned)
                    run.font.bold = True
                else:
                    # Remove inline markdown markers
                    cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', para_text)
                    cleaned = re.sub(r'\*(.*?)\*', r'\1', cleaned)
                    doc.add_paragraph(cleaned)

        # Sources
        if report.sources:
            doc.add_page_break()
            doc.add_heading("数据来源", level=1)
            for i, source in enumerate(report.sources, 1):
                doc.add_paragraph(f"{i}. {source}")

        # Metadata
        doc.add_paragraph()
        doc.add_paragraph(
            f"报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        doc.add_paragraph(f"质量评分: {report.quality_score:.2f}")

        doc.save(str(filepath))
        return filepath
