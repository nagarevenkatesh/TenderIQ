
from pathlib import Path
from collections import defaultdict
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    LongTable,
)

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


def _safe_text(value):
    """Convert arbitrary extracted values into readable report text."""
    if value is None:
        return "Not available"
    if isinstance(value, dict):
        return ", ".join(
            f"{key}: {val}" for key, val in value.items()
            if val is not None
        ) or "Not available"
    if isinstance(value, list):
        return "; ".join(_safe_text(item) for item in value)
    return str(value)


def _flatten_analysis(analysis):
    """Read the existing TenderIQ API response without fixed pump IDs."""
    rows = []

    for pump in analysis.get("pumps", []):
        pump_id = pump.get("pump_id", "Unknown")

        for item in pump.get("requirements", []):
            source = item.get("source") or {}
            location = source.get("location") or {}

            rows.append({
                "pump_id": pump_id,
                "equipment_type": "pump",
                "requirement": item.get("requirement", "Unclassified"),
                "value": _safe_text(item.get("value")),
                "evidence": item.get("evidence_text", ""),
                "filename": source.get("filename", "Unknown"),
                "page": location.get("page_number"),
                "location": _safe_text(
                    source.get("location_description")
                    or location
                ),
                "confidence": item.get("confidence", "unknown"),
                "confidence_score": item.get("confidence_score"),
                "review_status": item.get("review_status", "unverified"),
                "is_amended": bool(item.get("is_amended", False)),
                "superseded_values": _safe_text(
                    item.get("superseded_values", [])
                ),
            })

    pump_ids = {row["pump_id"] for row in rows}
    for equipment in analysis.get("equipment", []):
        equipment_id = equipment.get("equipment_id")
        if equipment.get("equipment_type") == "pump" and equipment_id in pump_ids:
            continue
        for item in equipment.get("requirements", []):
            source = item.get("source") or {}
            location = source.get("location") or {}
            rows.append({
                "pump_id": equipment_id or "Unidentified",
                "equipment_type": equipment.get("equipment_type", "other"),
                "requirement": item.get("requirement", "Unclassified"),
                "value": _safe_text(item.get("value")),
                "evidence": item.get("evidence_text", ""),
                "filename": source.get("filename", "Unknown"),
                "page": location.get("page_number"),
                "location": _safe_text(source.get("location_description") or location),
                "confidence": item.get("confidence", "unknown"),
                "confidence_score": item.get("confidence_score"),
                "review_status": item.get("review_status", "unverified"),
                "is_amended": bool(item.get("is_amended", False)),
                "superseded_values": _safe_text(item.get("superseded_values", [])),
            })

    return rows


def _validate_rows(rows):
    """
    Apply evidence-based report checks.
    PASS is reserved for explicitly verified requirements.
    """
    values_by_key = defaultdict(set)

    for row in rows:
        key = (
            row["equipment_type"],
            row["pump_id"],
            row["requirement"]
        )
        values_by_key[key].add(row["value"])

    results = []

    for row in rows:
        key = (row["equipment_type"], row["pump_id"], row["requirement"])
        has_conflict = len(values_by_key[key]) > 1

        if has_conflict:
            status = "CONFLICT"
            reason = "Different extracted values found for this equipment requirement."
        elif not row["evidence"].strip():
            status = "REVIEW"
            reason = "Supporting evidence is missing."
        elif row["page"] is None and row["location"] == "Not available":
            status = "REVIEW"
            reason = "Source location is unavailable."
        elif (
            row["confidence"].lower() == "low"
            or row.get("confidence_score") is None
            or row.get("confidence_score", 0) < 0.6
            or row["review_status"] != "verified"
        ):
            status = "REVIEW"
            reason = "Manual verification is required."
        else:
            status = "PASS"
            reason = "Requirement is marked verified and has supporting evidence."

        results.append({
            **row,
            "validation_status": status,
            "validation_reason": reason,
        })

    return results


def build_report_data(analysis):
    """Prepare report data from any TenderIQ analysis response."""
    if not isinstance(analysis, dict):
        raise ValueError("Analysis data must be a dictionary.")

    pumps = analysis.get("pumps")

    if not isinstance(pumps, list):
        raise ValueError("Analysis data does not contain a valid pumps list.")

    rows = _flatten_analysis(analysis)
    validated = _validate_rows(rows)

    statuses = [row["validation_status"] for row in validated]

    return {
        "analysis_id": analysis.get("analysis_id", "Not available"),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": analysis.get("summary", {}),
        "documents": analysis.get("documents", {}),
        "equipment": analysis.get("equipment", []),
        "commercial_requirements": analysis.get("non_technical_requirements", []),
        "warnings": [item for item in analysis.get("documents", {}).get("processed", []) if item.get("status") != "completed"] + analysis.get("documents", {}).get("failed", []),
        "total_pumps": len(pumps),
        "total_requirements": len(validated),
        "passed": statuses.count("PASS"),
        "review": statuses.count("REVIEW"),
        "conflicts": statuses.count("CONFLICT"),
        "requirements": validated,
        "amendments": [
            row for row in validated if row["is_amended"]
        ],
        "missing_data": [
            row for row in validated
            if row["value"] == "Not available"
            or not row["evidence"].strip()
        ],
    }


def generate_pdf_report(analysis, output_path):
    """Generate a PDF report using actual TenderIQ analysis results."""
    data = build_report_data(analysis)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontSize=20,
        spaceAfter=12,
    ))
    styles.add(ParagraphStyle(
        name="SmallCell",
        parent=styles["BodyText"],
        fontSize=7,
        leading=9,
        wordWrap="CJK",
    ))

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    story = [
        Paragraph("TenderIQ – Tender Analysis Report", styles["ReportTitle"]),
        Paragraph(
            f"Analysis ID: {escape(str(data['analysis_id']))}",
            styles["Normal"],
        ),
        Paragraph(
            f"Generated: {data['generated_at']}",
            styles["Normal"],
        ),
        Spacer(1, 8 * mm),
        Paragraph("1. Executive Summary", styles["Heading1"]),
    ]

    summary_rows = [
        ["Metric", "Result"],
        ["Documents processed",
         _safe_text(data["summary"].get("processed_documents", "Not available"))],
        ["Total pumps identified", str(data["total_pumps"])],
        ["Total equipment identified", str(len(data["equipment"]))],
        ["Technical requirements extracted", str(data["total_requirements"])],
        ["Passed", str(data["passed"])],
        ["Needs review", str(data["review"])],
        ["Conflicts", str(data["conflicts"])],
    ]

    summary_table = Table(summary_rows, colWidths=[75 * mm, 55 * mm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([summary_table, Spacer(1, 8 * mm)])

    story.append(Paragraph("2. Document Inventory and Processing", styles["Heading1"]))
    document_rows = [["Document", "Type", "Status", "OCR", "Pages processed", "Pages failed", "Error"]]
    for item in data["documents"].get("processed", []):
        document_rows.append([item.get("filename", "Unknown"), item.get("file_type", ""), item.get("status", ""), item.get("ocr_status", "not reported"), item.get("ocr_pages_processed", 0), item.get("ocr_pages_failed", 0), item.get("ocr_error") or ""])
    if len(document_rows) == 1:
        document_rows.append(["No processed document inventory was supplied.", "", "", "", "", "", ""])
    inventory_table = LongTable(document_rows, repeatRows=1, colWidths=[52*mm, 15*mm, 24*mm, 25*mm, 18*mm, 16*mm, 55*mm])
    inventory_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#17365D")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), 0.35, colors.grey), ("VALIGN", (0,0), (-1,-1), "TOP"), ("PADDING", (0,0), (-1,-1), 4)]))
    story.extend([inventory_table, Spacer(1, 8*mm)])

    story.append(Paragraph("Processing Warnings", styles["Heading2"]))
    warning_text = "<br/>".join(escape(f"{item.get('filename', 'Document')}: {item.get('error') or item.get('ocr_error') or 'Review extraction quality and source pages.'}") for item in data["warnings"])
    story.append(Paragraph(warning_text or "No processing warnings were reported.", styles["Normal"]))
    story.append(Spacer(1, 6*mm))

    story.append(Paragraph("3. Equipment Register", styles["Heading1"]))
    equipment_rows = [["Equipment ID", "Type", "Description", "Quantity", "Confidence", "Source", "Source Location"]]
    for item in data["equipment"]:
        source = (item.get("source_references") or [{}])[0]
        equipment_rows.append([item.get("equipment_id") or "Not supplied", item.get("equipment_type", "other"), item.get("description", ""), item.get("quantity") or "", item.get("confidence_score", ""), source.get("filename", ""), _safe_text(source.get("location", {}))])
    if len(equipment_rows) == 1:
        equipment_rows.append(["No equipment identified.", "", "", "", "", "", ""])
    equipment_table = LongTable(equipment_rows, repeatRows=1, colWidths=[25*mm, 20*mm, 60*mm, 15*mm, 20*mm, 45*mm, 40*mm])
    equipment_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#17365D")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), 0.35, colors.grey), ("VALIGN", (0,0), (-1,-1), "TOP"), ("PADDING", (0,0), (-1,-1), 4)]))
    story.extend([equipment_table, Spacer(1, 8*mm)])

    story.append(Paragraph(
        "4. Equipment Technical Requirements",
        styles["Heading1"],
    ))

    headers = [
        "Equipment ID", "Type", "Requirement", "Value", "Confidence Score",
        "Status", "Source", "Source Location", "Evidence",
    ]
    table_data = [headers]

    for row in data["requirements"]:
        table_data.append([
            Paragraph(escape(str(row["pump_id"])), styles["SmallCell"]),
            Paragraph(escape(str(row["equipment_type"])), styles["SmallCell"]),
            Paragraph(escape(str(row["requirement"])), styles["SmallCell"]),
            Paragraph(escape(row["value"]), styles["SmallCell"]),
            Paragraph(escape(str(row["confidence_score"] if row["confidence_score"] is not None else "Unknown")), styles["SmallCell"]),
            Paragraph(escape(row["validation_status"]), styles["SmallCell"]),
            Paragraph(escape(str(row["filename"])), styles["SmallCell"]),
            Paragraph(escape(str(row["location"] or "Not available")), styles["SmallCell"]),
            Paragraph(escape(str(row["evidence"] or "N/A")), styles["SmallCell"]),
        ])

    requirements_table = LongTable(
        table_data,
        repeatRows=1,
        colWidths=[
            20 * mm, 20 * mm, 24 * mm, 25 * mm, 17 * mm,
            20 * mm, 25 * mm, 35 * mm, 65 * mm,
        ],
    )
    requirements_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.extend([requirements_table, Spacer(1, 8 * mm)])

    story.append(Paragraph("5. Commercial and Contract Requirements", styles["Heading1"]))
    commercial_rows = [["Category", "Obligation", "Criticality", "Requirement", "Source", "Location", "Review"]]
    for item in data["commercial_requirements"]:
        source = item.get("source") or {}
        commercial_rows.append([item.get("category", ""), item.get("obligation", "unclear"), item.get("criticality", "low"), item.get("original_text", item.get("text", "")), source.get("filename", ""), _safe_text(source.get("location", {})), item.get("review_status", "pending")])
    if len(commercial_rows) == 1:
        commercial_rows.append(["No commercial requirements extracted.", "", "", "", "", "", ""])
    commercial_table = LongTable(commercial_rows, repeatRows=1, colWidths=[29*mm, 20*mm, 20*mm, 75*mm, 35*mm, 28*mm, 18*mm])
    commercial_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#17365D")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), 0.35, colors.grey), ("VALIGN", (0,0), (-1,-1), "TOP"), ("PADDING", (0,0), (-1,-1), 4)]))
    story.extend([commercial_table, Spacer(1, 8*mm)])

    story.append(Paragraph(
        "6. Amendment and Corrigendum Records",
        styles["Heading1"],
    ))

    amendment_rows = [
        ["Equipment ID", "Requirement", "Current value", "Superseded values", "Source", "Location"]
    ]

    for row in data["amendments"]:
        amendment_rows.append([
            row["pump_id"],
            row["requirement"],
            row["value"],
            row["superseded_values"],
            row["filename"],
            row["location"],
        ])

    if len(amendment_rows) == 1:
        amendment_rows.append(["No amendment records found.", "", "", "", "", ""])

    amendment_table = LongTable(
        amendment_rows,
        repeatRows=1,
        colWidths=[22 * mm, 30 * mm, 35 * mm, 55 * mm, 40 * mm, 35 * mm],
    )
    amendment_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([amendment_table, Spacer(1, 8 * mm)])

    story.append(Paragraph(
        "7. Items Requiring Manual Review",
        styles["Heading1"],
    ))

    review_rows = [
        ["Pump", "Requirement", "Reason", "Evidence"]
    ]

    for row in data["requirements"]:
        if row["validation_status"] in {"REVIEW", "CONFLICT"}:
            review_rows.append([
                row["pump_id"],
                row["requirement"],
                row["validation_reason"],
                row["evidence"] or "No evidence available",
            ])

    if len(review_rows) == 1:
        review_rows.append(["None identified", "", "", ""])

    review_table = LongTable(
        review_rows,
        repeatRows=1,
        colWidths=[25 * mm, 35 * mm, 75 * mm, 85 * mm],
    )
    review_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([review_table, Spacer(1, 8 * mm)])

    story.append(Paragraph(
        "Disclaimer: This report is generated from automatically extracted "
        "tender information. Extraction and automated checks do not constitute "
        "independent engineering verification. All technical specifications, "
        "amendments and bidding decisions must be reviewed by an authorized "
        "human reviewer before bid submission.",
        styles["Italic"],
    ))

    document.build(story)
    return output_path


def generate_excel_report(analysis, output_path):
    """Generate a multi-sheet Excel workbook from actual analysis data."""
    data = build_report_data(analysis)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    summary_sheet = workbook.active
    summary_sheet.title = "Executive Summary"

    summary_data = [
        ["TenderIQ – Tender Analysis Report"],
        ["Analysis ID", data["analysis_id"]],
        ["Generated At", data["generated_at"]],
        ["Total Pumps", data["total_pumps"]],
        ["Total Equipment", len(data["equipment"])],
        ["Total Requirements", data["total_requirements"]],
        ["Passed", data["passed"]],
        ["Needs Review", data["review"]],
        ["Conflicts", data["conflicts"]],
    ]

    for row in summary_data:
        summary_sheet.append(row)

    requirement_headers = [
        "Equipment ID", "Equipment Type", "Requirement", "Value", "Evidence",
        "Source File", "Page", "Source Location", "Confidence Score", "Confidence Level", "Review Status",
        "Validation Status", "Validation Reason",
        "Is Amended", "Superseded Values",
    ]

    requirements_sheet = workbook.create_sheet("Pump Requirements")
    requirements_sheet.append(requirement_headers)
    equipment_requirements_sheet = workbook.create_sheet("Equipment Technical Requirements")
    equipment_requirements_sheet.append(requirement_headers)

    validation_sheet = workbook.create_sheet("Validation Results")
    validation_sheet.append(requirement_headers)

    missing_sheet = workbook.create_sheet("Missing Data")
    missing_sheet.append(requirement_headers)

    conflicts_sheet = workbook.create_sheet("Conflicts")
    conflicts_sheet.append(requirement_headers)

    amendments_sheet = workbook.create_sheet("Amendments")
    amendments_sheet.append([
        "Equipment ID", "Requirement", "Current Value",
        "Superseded Values", "Source File", "Page", "Source Location",
    ])

    equipment_sheet = workbook.create_sheet("Equipment Register")
    equipment_sheet.append(["Equipment ID", "Type", "Description", "Quantity", "Confidence Score", "Needs Review", "Source File", "Source Location"])
    pump_register_sheet = workbook.create_sheet("Pump Register")
    pump_register_sheet.append(["Pump ID", "Description", "Quantity", "Requirement Count", "Confidence Score", "Needs Review", "Source Files"])
    for item in data["equipment"]:
        source = (item.get("source_references") or [{}])[0]
        equipment_sheet.append([item.get("equipment_id") or "Not supplied", item.get("equipment_type", "other"), item.get("description", ""), item.get("quantity") or "", item.get("confidence_score", ""), item.get("needs_review", True), source.get("filename", ""), _safe_text(source.get("location", {}))])
        if item.get("equipment_type") == "pump":
            pump_register_sheet.append([item.get("equipment_id") or "Not supplied", item.get("description", ""), item.get("quantity") or "", len(item.get("requirements", [])), item.get("confidence_score", ""), item.get("needs_review", True), ", ".join(ref.get("filename", "") for ref in item.get("source_references", []))])

    commercial_sheet = workbook.create_sheet("Commercial Requirements")
    commercial_sheet.append(["Category", "Requirement Type", "Obligation", "Criticality", "Reason", "Original Text", "Confidence Score", "Review Status", "Source File", "Source Location"])
    for item in data["commercial_requirements"]:
        source = item.get("source") or {}
        commercial_sheet.append([item.get("category", ""), item.get("requirement_type", ""), item.get("obligation", "unclear"), item.get("criticality", "low"), item.get("criticality_reason", ""), item.get("original_text", item.get("text", "")), item.get("criticality_confidence_score", ""), item.get("review_status", "pending"), source.get("filename", ""), _safe_text(source.get("location", {}))])

    inventory_sheet = workbook.create_sheet("Document Inventory")
    inventory_sheet.append(["Document", "Type", "Status", "OCR Attempted", "OCR Status", "OCR Pages Processed", "OCR Pages Failed", "OCR Error", "Pages Requiring Review"])
    for item in data["documents"].get("processed", []):
        inventory_sheet.append([item.get("filename", ""), item.get("file_type", ""), item.get("status", ""), item.get("ocr_attempted", False), item.get("ocr_status", "not reported"), item.get("ocr_pages_processed", 0), item.get("ocr_pages_failed", 0), item.get("ocr_error") or "", _safe_text(item.get("pages_requiring_review", []))])
    warnings_sheet = workbook.create_sheet("Processing Warnings")
    warnings_sheet.append(["Document", "Status", "OCR Status", "Warning Details"])
    for item in data["warnings"]:
        warnings_sheet.append([item.get("filename", ""), item.get("status", ""), item.get("ocr_status", ""), item.get("ocr_error") or "Review extraction quality and source pages."])
    for item in analysis.get("documents", {}).get("failed", []):
        warnings_sheet.append([item.get("filename", ""), "failed", "failed", item.get("error", "Document processing failed")])

    for row in data["requirements"]:
        values = [
            row["pump_id"],
            row["equipment_type"],
            row["requirement"],
            row["value"],
            row["evidence"],
            row["filename"],
            row["page"] or "",
            row["location"],
            row["confidence_score"] if row["confidence_score"] is not None else "",
            row["confidence"],
            row["review_status"],
            row["validation_status"],
            row["validation_reason"],
            row["is_amended"],
            row["superseded_values"],
        ]

        equipment_requirements_sheet.append(values)
        if row["equipment_type"] == "pump":
            requirements_sheet.append(values)
        validation_sheet.append(values)

        if row["validation_status"] in {"REVIEW", "CONFLICT"}:
            if row["validation_status"] == "CONFLICT":
                conflicts_sheet.append(values)
            else:
                missing_sheet.append(values)

        if row["is_amended"]:
            amendments_sheet.append([
                row["pump_id"],
                row["requirement"],
                row["value"],
                row["superseded_values"],
                row["filename"],
                row["page"] or "",
                row["location"],
            ])

    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2" if sheet.max_row > 1 else "A1"
        sheet.auto_filter.ref = sheet.dimensions

        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(
                fill_type="solid",
                fgColor="17365D",
            )
            cell.alignment = Alignment(
                horizontal="center",
                vertical="center",
                wrap_text=True,
            )

        for column_cells in sheet.columns:
            max_length = max(
                len(str(cell.value or ""))
                for cell in column_cells
            )
            width = min(max(max_length + 2, 12), 45)
            sheet.column_dimensions[
                get_column_letter(column_cells[0].column)
            ].width = width

        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(
                    vertical="top",
                    wrap_text=True,
                )

    workbook.save(output_path)
    return output_path
