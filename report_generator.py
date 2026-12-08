"""
report_generator.py
Builds downloadable DOCX and PDF versions of an analysis result, so
the user can save or share it outside the browser.
"""

import io
from datetime import datetime

from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem, Table, TableStyle,
)


def _bullet_or_none(items, fallback="None listed"):
    return items if items else [fallback]


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------

def generate_docx_report(result: dict, resume_name: str, job_title_hint: str = "") -> bytes:
    doc = Document()

    title = doc.add_heading("AI Resume Analysis Report", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta.add_run(
        f"Resume: {resume_name}  •  Generated {datetime.now().strftime('%b %d, %Y %I:%M %p')}"
    )
    meta_run.italic = True
    meta_run.font.size = Pt(10)

    # ATS Score
    doc.add_heading("ATS Match Score", level=1)
    score = result.get("ats_score", "N/A")
    score_para = doc.add_paragraph()
    score_run = score_para.add_run(f"{score} / 100")
    score_run.bold = True
    score_run.font.size = Pt(24)
    if isinstance(score, (int, float)):
        score_run.font.color.rgb = (
            RGBColor(0x27, 0xAE, 0x60) if score >= 75
            else RGBColor(0xF3, 0x9C, 0x12) if score >= 50
            else RGBColor(0xE7, 0x4C, 0x3C)
        )

    doc.add_paragraph(f"Interview Readiness: {result.get('interview_readiness', 'N/A')}")

    # Skills
    doc.add_heading("Matching Skills", level=1)
    for skill in _bullet_or_none(result.get("matching_skills", [])):
        doc.add_paragraph(skill, style="List Bullet")

    doc.add_heading("Missing Skills", level=1)
    for skill in _bullet_or_none(result.get("missing_skills", [])):
        doc.add_paragraph(skill, style="List Bullet")

    # Strengths / Weaknesses
    doc.add_heading("Strengths", level=1)
    for s in _bullet_or_none(result.get("strengths", [])):
        doc.add_paragraph(s, style="List Bullet")

    doc.add_heading("Weaknesses", level=1)
    for w in _bullet_or_none(result.get("weaknesses", [])):
        doc.add_paragraph(w, style="List Bullet")

    # Suggestions
    doc.add_heading("Prioritized Suggestions", level=1)
    suggestions = result.get("suggestions", {})
    for priority_label, key in [("High Priority", "high"), ("Medium Priority", "medium"), ("Low Priority", "low")]:
        doc.add_heading(priority_label, level=2)
        for item in _bullet_or_none(suggestions.get(key, [])):
            doc.add_paragraph(item, style="List Bullet")

    # Rewritten summary
    doc.add_heading("Suggested Improved Summary", level=1)
    doc.add_paragraph(result.get("rewritten_summary", ""))

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def generate_pdf_report(result: dict, resume_name: str, job_title_hint: str = "") -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=LETTER,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleCenter", parent=styles["Title"], alignment=1, spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "Meta", parent=styles["Normal"], alignment=1, textColor=colors.grey, spaceAfter=18,
    )
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], spaceBefore=14, spaceAfter=6)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], spaceBefore=8, spaceAfter=4)
    body = styles["Normal"]

    score = result.get("ats_score", "N/A")
    score_color = (
        colors.HexColor("#27AE60") if isinstance(score, (int, float)) and score >= 75
        else colors.HexColor("#F39C12") if isinstance(score, (int, float)) and score >= 50
        else colors.HexColor("#E74C3C")
    )
    score_style = ParagraphStyle(
        "Score", parent=styles["Normal"], fontSize=28, textColor=score_color, spaceAfter=10,
    )

    elements = [
        Paragraph("AI Resume Analysis Report", title_style),
        Paragraph(
            f"Resume: {resume_name} &nbsp;&bull;&nbsp; Generated {datetime.now().strftime('%b %d, %Y %I:%M %p')}",
            meta_style,
        ),
        Paragraph("ATS Match Score", h1),
        Paragraph(f"{score} / 100", score_style),
        Paragraph(f"Interview Readiness: {result.get('interview_readiness', 'N/A')}", body),
    ]

    def add_bullet_section(heading, items, level=h1):
        elements.append(Paragraph(heading, level))
        elements.append(
            ListFlowable(
                [ListItem(Paragraph(item, body)) for item in _bullet_or_none(items)],
                bulletType="bullet",
            )
        )

    add_bullet_section("Matching Skills", result.get("matching_skills", []))
    add_bullet_section("Missing Skills", result.get("missing_skills", []))
    add_bullet_section("Strengths", result.get("strengths", []))
    add_bullet_section("Weaknesses", result.get("weaknesses", []))

    elements.append(Paragraph("Prioritized Suggestions", h1))
    suggestions = result.get("suggestions", {})
    for priority_label, key in [("High Priority", "high"), ("Medium Priority", "medium"), ("Low Priority", "low")]:
        add_bullet_section(priority_label, suggestions.get(key, []), level=h2)

    elements.append(Paragraph("Suggested Improved Summary", h1))
    elements.append(Paragraph(result.get("rewritten_summary", ""), body))

    doc.build(elements)
    buffer.seek(0)
    return buffer.getvalue()
