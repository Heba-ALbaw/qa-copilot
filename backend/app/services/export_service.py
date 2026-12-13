from datetime import datetime
from html import escape
from io import BytesIO
from typing import Any

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


def _test_item_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for item in payload.get("items", []) or []:
        rows.append({
            "ID": item.get("id", ""),
            "Title": item.get("title", ""),
            "Type": item.get("type", ""),
            "Preconditions": item.get("preconditions", ""),
            "Steps": "\n".join(item.get("steps", []) or []),
            "Expected Result": item.get("expected_result", ""),
            "Priority": item.get("priority", ""),
            "Severity": item.get("severity", ""),
            "Requirement Reference": item.get("requirement_reference", ""),
        })
    return rows


def _workbook_sheets(kind: str, payload: dict[str, Any]) -> dict[str, pd.DataFrame]:
    if kind in {"test_cases", "scenarios", "acceptance_tests"}:
        rows = _test_item_rows(payload)
        if kind == "test_cases":
            title = "All Test Cases"
            categories = ["positive", "negative", "boundary", "edge", "functional"]
            grouped = {category: [row for row in rows if str(row.get("Type", "")).lower() == category] for category in categories}
            overview = [{"Metric": "Total test cases", "Value": len(rows)}]
            overview.extend({"Metric": f"{category.title()} tests", "Value": len(group)} for category, group in grouped.items())
            overview.extend({"Metric": f"{priority} priority", "Value": sum(1 for row in rows if str(row.get("Priority", "")).title() == priority)} for priority in ["High", "Medium", "Low"])
            sheets = {"Overview": pd.DataFrame(overview), title: pd.DataFrame(rows or [{"Status": "No generated items"}])}
            for category, group in grouped.items():
                if group:
                    sheets[category.title()] = pd.DataFrame(group)
            return sheets
        if kind == "scenarios":
            grouped = {
                "Happy Path": [row for row in rows if str(row.get("Type", "")).lower() == "happy_path"],
                "Negative": [row for row in rows if str(row.get("Type", "")).lower() == "negative"],
                "Regression": [row for row in rows if str(row.get("Type", "")).lower() == "regression"],
                "Integration": [row for row in rows if str(row.get("Type", "")).lower() == "integration"],
            }
            sheets = {"Overview": pd.DataFrame([{"Metric": "Total scenarios", "Value": len(rows)}]),
                      "All Scenarios": pd.DataFrame(rows or [{"Status": "No generated scenarios"}])}
            for sheet, group in grouped.items():
                if group:
                    sheets[sheet] = pd.DataFrame(group)
            return sheets
        grouped = {
            "High Priority": [row for row in rows if str(row.get("Priority", "")).title() == "High"],
            "Medium Priority": [row for row in rows if str(row.get("Priority", "")).title() == "Medium"],
            "Low Priority": [row for row in rows if str(row.get("Priority", "")).title() == "Low"],
        }
        sheets = {"Overview": pd.DataFrame([{"Metric": "Total acceptance tests", "Value": len(rows)}]),
                  "All Acceptance Tests": pd.DataFrame(rows or [{"Status": "No generated acceptance tests"}])}
        for sheet, group in grouped.items():
            if group:
                sheets[sheet] = pd.DataFrame(group)
        return sheets

    if kind == "gap_analysis":
        issue_rows = []
        sheets: dict[str, pd.DataFrame] = {}
        categories = [
            ("ambiguities", "Ambiguities", "Ambiguities"),
            ("missing_requirements", "Missing Requirements", "Missing Requirements"),
            ("contradictions", "Contradictions", "Contradictions"),
            ("missing_acceptance_criteria", "Missing Acceptance Criteria", "Missing Criteria"),
            ("risks", "Risks", "Risks"),
        ]
        for key, label, sheet_name in categories:
            category_rows = []
            for issue in payload.get(key, []) or []:
                row = {"Category": label, **({str(k).replace("_", " ").title(): v for k, v in issue.items()} if isinstance(issue, dict) else {"Item": str(issue)})}
                category_rows.append(row)
                issue_rows.append(row)
            if category_rows:
                sheets[sheet_name] = pd.DataFrame(category_rows)
        overview = [{"Metric": "Executive Observation", "Value": payload.get("executive_observation", "")},
                    {"Metric": "Coverage Estimate", "Value": payload.get("coverage_estimate", "Not measured")},
                    {"Metric": "Total findings", "Value": len(issue_rows)}]
        return {"Overview": pd.DataFrame(overview), "All Findings": pd.DataFrame(issue_rows or [{"Status": "No findings returned"}]), **sheets}

    if kind == "summary":
        content = {
            "Executive Summary": payload.get("executive_summary", ""),
            "Functional Summary": payload.get("functional_summary", ""),
            "Technical Summary": payload.get("technical_summary", ""),
        }
        sheets = {name: pd.DataFrame([{ "Section": name, "Content": value }]) for name, value in content.items()}
        sheets["Key Unknowns"] = pd.DataFrame([{"Unknown": item} for item in payload.get("key_unknowns", [])] or [{"Unknown": "None returned"}])
        return sheets

    if kind == "risk_analysis":
        rows = [{str(k).replace("_", " ").title(): v for k, v in row.items()} for row in payload.get("risks", []) or []]
        sheets = {"Overview": pd.DataFrame([{"Metric": "Total risks", "Value": len(rows)}]),
                  "Risk Register": pd.DataFrame(rows or [{"Status": "No risks returned"}])}
        for level in ["High", "Medium", "Low"]:
            subset = [row for row in rows if str(row.get("Severity", "")).title() == level]
            if subset:
                sheets[f"{level} Risks"] = pd.DataFrame(subset)
        return sheets

    return {"Results": pd.DataFrame([{"Content": str(payload)}])}


def create_excel(kind: str, payload: dict[str, Any]) -> bytes:
    output = BytesIO()
    sheets = _workbook_sheets(kind, payload)
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for sheet_name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=sheet_name[:31], index=False)
        workbook = writer.book
        header_fill = PatternFill("solid", fgColor="1D4ED8")
        header_font = Font(name="Aptos", bold=True, color="FFFFFF")
        for worksheet in workbook.worksheets:
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions
            for cell in worksheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            for column_cells in worksheet.columns:
                values = [len(str(cell.value or "")) for cell in column_cells]
                width = min(max(max(values, default=10) + 2, 12), 48)
                worksheet.column_dimensions[column_cells[0].column_letter].width = width
            for row in worksheet.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
            worksheet.row_dimensions[1].height = 28
    return output.getvalue()


def _flatten_pdf_sections(kind: str, payload: dict[str, Any]) -> tuple[list[tuple[str, str]], list[dict[str, Any]]]:
    sections: list[tuple[str, str]] = []
    table_rows: list[dict[str, Any]] = []
    if kind in {"test_cases", "scenarios", "acceptance_tests"}:
        table_rows = _test_item_rows(payload)
    elif kind == "summary":
        for label, key in [
            ("Executive Summary", "executive_summary"),
            ("Functional Summary", "functional_summary"),
            ("Technical Summary", "technical_summary"),
        ]:
            sections.append((label, str(payload.get(key, "Not provided"))))
        unknowns = payload.get("key_unknowns", []) or []
        if unknowns:
            sections.append(("Key Unknowns", "\n".join(f"• {item}" for item in unknowns)))
    elif kind == "gap_analysis":
        sections.append(("Executive Observation", str(payload.get("executive_observation", "Not provided"))))
        for key, label in [
            ("ambiguities", "Ambiguities"),
            ("missing_requirements", "Missing Requirements"),
            ("contradictions", "Contradictions"),
            ("missing_acceptance_criteria", "Missing Acceptance Criteria"),
            ("risks", "Risks"),
        ]:
            for entry in payload.get(key, []) or []:
                if isinstance(entry, dict):
                    table_rows.append({"Category": label, **{str(k).replace("_", " ").title(): v for k, v in entry.items()}})
                else:
                    table_rows.append({"Category": label, "Item": str(entry)})
    elif kind == "risk_analysis":
        table_rows = [{str(k).replace("_", " ").title(): v for k, v in row.items()} for row in payload.get("risks", []) or []]
    else:
        sections.append(("Result", str(payload)))
    return sections, table_rows


def create_pdf(kind: str, payload: dict[str, Any], title: str | None = None) -> bytes:
    output = BytesIO()
    page_size = landscape(A4) if kind in {"test_cases", "scenarios", "acceptance_tests", "gap_analysis", "risk_analysis"} else A4
    doc = BaseDocTemplate(output, pagesize=page_size, rightMargin=14 * mm, leftMargin=14 * mm,
                          topMargin=22 * mm, bottomMargin=18 * mm, title=title or "QA Copilot Export")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")

    def decorate(canvas, document):
        canvas.saveState()
        width, height = page_size
        canvas.setFillColor(colors.HexColor("#0F172A"))
        canvas.rect(0, height - 13 * mm, width, 13 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(14 * mm, height - 8.5 * mm, "QA COPILOT  /  REQUIREMENTS INTELLIGENCE")
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.setFont("Helvetica", 8)
        canvas.drawString(14 * mm, 9 * mm, f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}  •  Portfolio tool output")
        canvas.drawRightString(width - 14 * mm, 9 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="main", frames=frame, onPage=decorate)])
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="QATitle", parent=styles["Title"], fontName="Helvetica-Bold",
                              fontSize=19, leading=24, alignment=TA_LEFT, textColor=colors.HexColor("#0F172A"), spaceAfter=10))
    styles.add(ParagraphStyle(name="QASection", parent=styles["Heading2"], fontName="Helvetica-Bold",
                              fontSize=12, leading=15, textColor=colors.HexColor("#1D4ED8"), spaceBefore=10, spaceAfter=5))
    styles.add(ParagraphStyle(name="QABody", parent=styles["BodyText"], fontName="Helvetica",
                              fontSize=8.5, leading=12, spaceAfter=4))
    styles.add(ParagraphStyle(name="QACell", parent=styles["BodyText"], fontName="Helvetica",
                              fontSize=7, leading=9, splitLongWords=1))
    styles.add(ParagraphStyle(name="QACellHeader", parent=styles["BodyText"], fontName="Helvetica-Bold",
                              fontSize=7, leading=9, textColor=colors.white))

    export_title = title or {
        "test_cases": "Generated Test Cases", "scenarios": "Test Scenarios",
        "acceptance_tests": "Acceptance Tests / UAT", "gap_analysis": "Requirement Gap Analysis",
        "summary": "Requirements Summary", "risk_analysis": "QA Risk Analysis",
    }.get(kind, "QA Copilot Export")
    story = [Paragraph(escape(export_title), styles["QATitle"]),
             Paragraph(f"Artifact type: {escape(kind.replace('_', ' ').title())}", styles["QABody"]),
             Spacer(1, 3 * mm)]
    sections, rows = _flatten_pdf_sections(kind, payload)
    for heading, body in sections:
        story.append(Paragraph(escape(heading), styles["QASection"]))
        story.append(Paragraph(escape(body).replace("\n", "<br/>"), styles["QABody"]))
    if rows:
        story.append(Paragraph("Detailed Results", styles["QASection"]))
        headers = list(dict.fromkeys(key for row in rows for key in row.keys()))
        data = [[Paragraph(escape(str(header)), styles["QACellHeader"]) for header in headers]]
        for row in rows[:100]:
            cells = []
            for header in headers:
                value = row.get(header, "")
                text = escape(str(value)).replace("\n", "<br/>")
                cells.append(Paragraph(text[:3000], styles["QACell"]))
            data.append(cells)
        available_width = doc.width
        col_width = available_width / max(1, len(headers))
        table = Table(data, colWidths=[col_width] * len(headers), repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1D4ED8")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(table)
    if not sections and not rows:
        story.append(Paragraph("No exportable content was returned.", styles["QABody"]))
    doc.build(story)
    return output.getvalue()
