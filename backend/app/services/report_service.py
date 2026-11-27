"""
PolicyBridge AI — Report generation service using ReportLab (Phase 7)
Produces traceable PDF policy barrier reports with all 13 spec sections,
XML-escaped content, and clear Draft vs Reviewed classification labels.
"""
import io
import logging
import os
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import List
from xml.sax.saxutils import escape as xml_escape

logger = logging.getLogger(__name__)

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable, PageBreak, Image,
    )
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    logger.warning("ReportLab not installed. Report generation will not work.")


NAVY = colors.HexColor("#1a2744")
TEAL = colors.HexColor("#0d7a8a")
LIGHT_GREY = colors.HexColor("#f4f6f9")
MID_GREY = colors.HexColor("#6b7280")
RED = colors.HexColor("#dc2626")
GREEN = colors.HexColor("#16a34a")
AMBER = colors.HexColor("#d97706")


def _esc(val: object) -> str:
    """Safely XML-escape arbitrary text for ReportLab Paragraph rendering."""
    if val is None:
        return "—"
    return xml_escape(str(val))


def _finding_classification_label(f: dict) -> str:
    """
    Map finding state to the exact 5 labels defined in Section 15:
    - AI-generated draft
    - Evidence-verified draft
    - Human-reviewed
    - Rejected
    - Insufficient evidence
    """
    review_status = f.get("review_status")
    evidence_status = f.get("evidence_status")
    if review_status == "approved":
        return "Human-reviewed"
    if review_status == "rejected":
        return "Rejected"
    if evidence_status == "insufficient":
        return "Insufficient evidence"
    if evidence_status == "verified":
        return "Evidence-verified draft"
    return "AI-generated draft"


def _get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="Cover_Title", fontSize=24, textColor=NAVY, spaceAfter=12,
        fontName="Helvetica-Bold", leading=30,
    ))
    styles.add(ParagraphStyle(
        name="Section_Header", fontSize=14, textColor=NAVY, spaceAfter=6,
        spaceBefore=16, fontName="Helvetica-Bold",
    ))
    styles.add(ParagraphStyle(
        name="Sub_Header", fontSize=11, textColor=TEAL, spaceAfter=4,
        fontName="Helvetica-Bold",
    ))
    styles.add(ParagraphStyle(
        name="Body_Text", fontSize=10, spaceAfter=6, leading=14,
    ))
    styles.add(ParagraphStyle(
        name="Quote_Text", fontSize=9, textColor=colors.HexColor("#374151"),
        backColor=LIGHT_GREY, leftIndent=16, rightIndent=16, spaceAfter=6,
        spaceBefore=4, leading=13,
    ))
    styles.add(ParagraphStyle(
        name="Disclaimer", fontSize=8, textColor=MID_GREY, leading=12,
    ))
    styles.add(ParagraphStyle(
        name="Warning", fontSize=9, textColor=RED, leading=12,
    ))
    return styles


def generate_report_pdf(
    document_data: dict,
    analysis_data: dict,
    requirements: List[dict],
    findings: List[dict],
    report_type: str,
    generated_by_name: str,
) -> bytes:
    """
    Generate a traceable PDF analysis report following Section 15 specification.
    When report_type == "reviewed", ONLY approved findings are included.
    When report_type == "draft", the report is clearly labelled UNREVIEWED AI ANALYSIS.
    """
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("ReportLab not installed. Run: pip install reportlab")

    buf = io.BytesIO()
    report_id = str(uuid.uuid4())[:8].upper()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=2 * cm, bottomMargin=2 * cm,
        leftMargin=2.2 * cm, rightMargin=2.2 * cm,
        title=f"PolicyBridge AI - {document_data.get('title', 'Policy Analysis')}",
    )

    styles = _get_styles()
    story = []

    # 1. Cover, PolicyBridge AI Branding & Report ID + 2. Document Metadata
    logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
    if os.path.exists(logo_path):
        story.append(Image(logo_path, width=4.5 * cm, height=3.0 * cm))
        story.append(Spacer(1, 0.4 * cm))
    else:
        story.append(Spacer(1, 1.5 * cm))
    story.append(Paragraph("PolicyBridge AI", styles["Cover_Title"]))
    story.append(Paragraph(
        "Evidence-based policy intelligence for more accessible public services.",
        styles["Body_Text"],
    ))
    story.append(HRFlowable(width="100%", thickness=2, color=NAVY))
    story.append(Spacer(1, 0.4 * cm))

    report_label = "REVIEWED POLICY ANALYSIS REPORT" if report_type == "reviewed" else "UNREVIEWED AI ANALYSIS (DRAFT)"
    label_color = GREEN if report_type == "reviewed" else AMBER
    story.append(Paragraph(
        f'<font color="#{label_color.hexval()[2:]}"><b>{report_label}</b></font>',
        styles["Sub_Header"],
    ))
    story.append(Spacer(1, 0.4 * cm))

    meta = [
        ["Report ID", report_id],
        ["Analysis ID", str(analysis_data.get("id") or "—")[:12]],
        ["Policy Document", str(document_data.get("title") or "—")],
        ["Department / Authority", str(document_data.get("department") or "—")],
        ["Jurisdiction", str(document_data.get("jurisdiction") or "—").title()],
        ["Domain", str(document_data.get("domain") or "—")],
        ["Document Type", str(document_data.get("document_type") or "—").replace("_", " ").title()],
        ["Total Pages", str(document_data.get("total_pages") or "—")],
        ["Generated", generated_at],
        ["Generated By", generated_by_name],
    ]
    t = Table(meta, colWidths=[5 * cm, 11.5 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_GREY),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.5 * cm))

    story.append(Paragraph(
        "<b>IMPORTANT NOTICE:</b> AI-generated analysis is preliminary and requires expert human review. "
        "Findings indicate potential administrative barriers requiring review — not proven discriminatory or unlawful rules. "
        "This report has not been approved by any government authority unless documented separately.",
        styles["Warning"],
    ))
    story.append(PageBreak())

    # 3. Executive Summary
    approved_findings = [f for f in findings if f.get("review_status") == "approved"]
    display_findings = approved_findings if report_type == "reviewed" else findings
    barrier_findings = [f for f in display_findings if f.get("category") != "none"]

    story.append(Paragraph("1. Executive Summary", styles["Section_Header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEAL))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph(
        f"This report presents a structured assessment of <b>{_esc(document_data.get('title'))}</b>. "
        f"Report classification: <b>{_esc(report_label)}</b>. "
        f"Total extracted requirements: <b>{len(requirements)}</b>. "
        f"Findings included in this report: <b>{len(display_findings)}</b> "
        f"(potential barriers: <b>{len(barrier_findings)}</b>; human-approved total: <b>{len(approved_findings)}</b>).",
        styles["Body_Text"],
    ))
    if barrier_findings:
        cats = Counter(f.get("category", "unknown") for f in barrier_findings)
        cat_text = " | ".join(f"{_esc(k.title())}: {v}" for k, v in cats.most_common())
        story.append(Paragraph(f"<b>Barrier Categories:</b> {cat_text}", styles["Body_Text"]))

    # 4. Scope & Methodology + 5. Document Extraction Quality & Limitations
    story.append(Paragraph("2. Scope, Methodology & Extraction Quality", styles["Section_Header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEAL))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph(
        "Analysis pipeline: (1) PyMuPDF page-by-page extraction preserving original page numbers, "
        "(2) overlapping chunk indexing in ChromaDB scoped strictly to this document ID, "
        "(3) LLM-assisted structured requirement extraction, (4) 6-category administrative barrier assessment, "
        "(5) alternative proposals with verification safeguards, and (6) Pydantic schema and quote verification.",
        styles["Body_Text"],
    ))
    warnings_list = document_data.get("extraction_warnings") or []
    if warnings_list:
        story.append(Paragraph(f"<b>Extraction Warnings ({len(warnings_list)}):</b>", styles["Body_Text"]))
        for w in warnings_list[:10]:
            story.append(Paragraph(f"• {_esc(w)}", styles["Disclaimer"]))
    else:
        story.append(Paragraph("Extraction quality: All pages extracted without quality warnings.", styles["Disclaimer"]))

    # 6. Extracted Requirements
    story.append(Paragraph("3. Extracted Policy Requirements", styles["Section_Header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEAL))
    story.append(Spacer(1, 0.2 * cm))
    for i, req in enumerate(requirements, 1):
        story.append(Paragraph(f"{i}. {_esc(req.get('title', 'Requirement'))}", styles["Sub_Header"]))
        story.append(Paragraph(_esc(req.get("requirement_text", "")), styles["Body_Text"]))
        story.append(Paragraph(
            f"Type: {_esc(req.get('requirement_type'))} | Status: {_esc(req.get('mandatory_status'))} | "
            f"Page: {_esc(req.get('page_number'))} | Section: {_esc(req.get('section_reference'))}",
            styles["Disclaimer"],
        ))
        if req.get("evidence_quote"):
            story.append(Paragraph(f'"{_esc(req["evidence_quote"])}"', styles["Quote_Text"]))

    story.append(PageBreak())

    # 7. Potential Administrative Barriers + 8. Evidence Table + 9. Affected Groups + 10. Proposals + 11. Safeguards + 12. Reviewer Decisions
    story.append(Paragraph("4. Potential Administrative Barriers & Evidence", styles["Section_Header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEAL))
    story.append(Spacer(1, 0.2 * cm))

    if not display_findings:
        story.append(Paragraph("No findings qualify for display in this report.", styles["Body_Text"]))
    else:
        # 8. Evidence Summary Table
        ev_rows = [["Finding", "Classification", "Page(s)", "Evidence Quotation (Excerpt)"]]
        for idx, f in enumerate(display_findings, 1):
            refs = f.get("evidence_references") or []
            pages_str = ", ".join(str(r.get("page_number")) for r in refs) or "—"
            excerpt = (refs[0].get("quote", "")[:120] + "...") if refs else "No passage cited"
            ev_rows.append([
                f"F{idx}: {str(f.get('title', ''))[:40]}",
                _finding_classification_label(f),
                pages_str,
                excerpt,
            ])
        ev_table = Table(ev_rows, colWidths=[4.5 * cm, 3.2 * cm, 1.8 * cm, 7.0 * cm], repeatRows=1)
        ev_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(ev_table)
        story.append(Spacer(1, 0.5 * cm))

        for i, f in enumerate(display_findings, 1):
            label = _finding_classification_label(f)
            story.append(Paragraph(f"Finding {i}: {_esc(f.get('title', 'Untitled'))}", styles["Sub_Header"]))
            story.append(Paragraph(
                f"Label: <b>{_esc(label)}</b> | Category: {_esc(str(f.get('category', '—')).title())} | "
                f"Indicative Confidence: {_esc(str(f.get('confidence_label', '—')).title())} | "
                f"Evidence Status: {_esc(str(f.get('evidence_status', '—')).title())}",
                styles["Disclaimer"],
            ))
            story.append(Paragraph(_esc(f.get("explanation", "")), styles["Body_Text"]))

            if f.get("impact_text"):
                story.append(Paragraph(f"<b>Potential Impact:</b> {_esc(f['impact_text'])}", styles["Body_Text"]))

            # 9. Affected Groups
            groups = f.get("affected_groups_json") or []
            if groups:
                story.append(Paragraph("<b>Potentially Affected Groups &amp; Reasoning:</b>", styles["Body_Text"]))
                for g in groups:
                    if isinstance(g, dict):
                        story.append(Paragraph(
                            f"• <b>{_esc(g.get('group'))}</b> ({_esc(g.get('basis'))}): {_esc(g.get('reasoning'))}",
                            styles["Body_Text"],
                        ))

            # Source Evidence Passages
            refs = f.get("evidence_references") or []
            if refs:
                story.append(Paragraph("<b>Source Evidence Passages:</b>", styles["Body_Text"]))
                for ev in refs:
                    story.append(Paragraph(
                        f'[Page {_esc(ev.get("page_number"))}] "{_esc((ev.get("quote") or "")[:400])}"',
                        styles["Quote_Text"],
                    ))

            # 10 & 11. Proposed Alternatives, Safeguards & Trade-offs
            rec = f.get("recommendation")
            if rec:
                story.append(Paragraph(
                    f"<b>Proposed Alternative (Preliminary — Not Enacted):</b> {_esc(rec.get('proposal'))}",
                    styles["Body_Text"],
                ))
                if rec.get("safeguards_json"):
                    sg = "; ".join(str(s) for s in rec["safeguards_json"]) if isinstance(rec["safeguards_json"], list) else str(rec["safeguards_json"])
                    story.append(Paragraph(f"<b>Verification Safeguards:</b> {_esc(sg)}", styles["Body_Text"]))
                if rec.get("risks_json"):
                    rk = "; ".join(str(r) for r in rec["risks_json"]) if isinstance(rec["risks_json"], list) else str(rec["risks_json"])
                    story.append(Paragraph(f"<b>Risks &amp; Trade-offs:</b> {_esc(rk)}", styles["Body_Text"]))

            # 12. Reviewer Decisions & Comments
            revs = f.get("reviews") or []
            if revs:
                story.append(Paragraph("<b>Human Review Decisions:</b>", styles["Body_Text"]))
                for rev in revs:
                    story.append(Paragraph(
                        f"• <b>{_esc(str(rev.get('decision', '')).replace('_', ' ').title())}</b> "
                        f"by {_esc(rev.get('reviewer_name', 'Reviewer'))}: {_esc(rev.get('comment') or 'No comment')}",
                        styles["Disclaimer"],
                    ))

            story.append(HRFlowable(width="85%", thickness=0.5, color=colors.grey))
            story.append(Spacer(1, 0.3 * cm))

    story.append(PageBreak())

    # 13. Limitations and Disclaimer
    story.append(Paragraph("5. Limitations and Disclaimer", styles["Section_Header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEAL))
    story.append(Spacer(1, 0.2 * cm))
    limitations = [
        "AI-generated analysis is preliminary and requires expert human review before any policy action.",
        "Flagged findings identify potential administrative barriers requiring review, not proven unlawful or discriminatory rules.",
        "Indicative confidence scores are model estimates, not statistically calibrated probabilities.",
        "Extraction accuracy depends on PDF text structure; scanned pages require OCR.",
        "This system does not automatically amend government policies or determine citizen eligibility.",
        "This report does not constitute legal advice and is not government-approved unless explicitly authorised.",
    ]
    for point in limitations:
        story.append(Paragraph(f"• {_esc(point)}", styles["Body_Text"]))

    doc.build(story)
    return buf.getvalue()
