import re
import string
from pathlib import Path
from collections import defaultdict

from app.services.document_processor import process_document
from app.services.pump_extractor import discover_equipment, identify_pumps


SUPPORTED_EXTENSIONS = {".pdf", ".xlsx", ".png", ".jpg", ".jpeg"}

PUMP_ID_REGEX = re.compile(r"(?<![A-Za-z0-9])(?:[A-Z]{1,8}[-/][A-Z0-9]{1,8}(?:[-/][A-Z0-9]{1,8})?|[A-Z]{1,6}\d{1,5}|\d{1,4}-[A-Z]{1,5}-\d{1,5})(?![A-Za-z0-9])", re.IGNORECASE)
DATA_SHEET_HEADING_REGEX = re.compile(
    r"\bDATA\s*SHEET\s*(?:NO\.?\s*)?(DS[-\s]?\d{2})\b",
    re.IGNORECASE,
)
DS_CODE_REGEX = re.compile(r"\bDS[-\s]?(\d{2})\b", re.IGNORECASE)
ROW_NUMBER_REGEX = re.compile(r"^\s*(\d{1,2})\s*$")


def canonical_pump_id(value: str) -> str:
    return (value or "").strip().upper().replace("/", "-").replace(" ", "-")


def get_source_role(filename: str) -> str:
    name = filename.lower()
    if "corrigendum" in name or "addendum" in name or "amendment" in name:
        return "amendment"
    if any(term in name for term in ("reference only", "as-built", "as built", "existing asset register")):
        return "reference_only"
    return "tender_source"


def extract_source_lines(result: dict) -> list:
    """Flatten extracted content while retaining page/sheet/line locations."""
    extraction = result["extraction_result"]
    lines = []

    if "pages" in extraction:
        for page in extraction["pages"]:
            for line in page.get("text", "").splitlines():
                if line.strip():
                    lines.append({
                        "text": line.strip(),
                        "location": {"page_number": page["page_number"]},
                        "ocr_used": bool(page.get("ocr_used")),
                    })

    elif "sheets" in extraction:
        for sheet in extraction["sheets"]:
            for row in sheet["rows"]:
                row_text = " | ".join(row["values"]).strip()
                if row_text:
                    lines.append({
                        "text": row_text,
                        "location": {
                            "sheet_name": sheet["sheet_name"],
                            "row_number": row["row_number"],
                        },
                        "ocr_used": False,
                    })

    elif "extracted_text" in extraction:
        for line_number, line in enumerate(
            extraction.get("extracted_text", "").splitlines(), start=1
        ):
            if line.strip():
                lines.append({
                    "text": line.strip(),
                    "location": {"image_line_number": line_number},
                    "ocr_used": True,
                })

    return lines


def indices_for_location(source_lines: list, line_index: int) -> list:
    if not 0 <= line_index < len(source_lines):
        return []

    location = source_lines[line_index]["location"]

    if "page_number" in location:
        key, value = "page_number", location["page_number"]
    elif "sheet_name" in location:
        key, value = "sheet_name", location["sheet_name"]
    elif "image_line_number" in location:
        return [
            i for i, item in enumerate(source_lines)
            if "image_line_number" in item["location"]
        ]
    else:
        return [line_index]

    return [
        i for i, item in enumerate(source_lines)
        if item["location"].get(key) == value
    ]


def make_reference(
    filename: str,
    source_role: str,
    source_line: dict,
    context_lines: list,
    context_scope: str,
    context_complete: bool,
    **extra,
) -> dict:
    reference = {
        "filename": filename,
        "source_role": source_role,
        "location": source_line["location"],
        "ocr_used": bool(source_line.get("ocr_used")),
        "source_text": source_line["text"],
        "context": [
            {"text": item["text"], "location": item["location"]}
            for item in context_lines
        ],
        "context_scope": context_scope,
        "context_complete": context_complete,
        "requires_review": (
            source_role == "reference_only" or not context_complete
        ),
    }
    reference.update(extra)
    return reference


def find_data_sheet_sections(source_lines: list) -> list:
    """
    Find DS sections in a document. A section starts at a DATA SHEET DS-xx
    heading and ends immediately before the next such heading.
    The section can span more than one PDF page.
    """
    heading_positions = []
    for index, item in enumerate(source_lines):
        match = DATA_SHEET_HEADING_REGEX.search(item["text"])
        if match:
            ds_match = DS_CODE_REGEX.search(match.group(1))
            if ds_match:
                heading_positions.append((index, f"DS-{ds_match.group(1)}"))

    sections = []
    for position, (start, ds_number) in enumerate(heading_positions):
        end = (
            heading_positions[position + 1][0]
            if position + 1 < len(heading_positions)
            else len(source_lines)
        )
        section_lines = source_lines[start:end]
        section_text = "\n".join(item["text"] for item in section_lines)

        pump_ids = sorted({
            canonical_pump_id(item["pump_id"])
            for item in identify_pumps(section_text) if item.get("pump_id")
        })

        # The heading line is used as the source location for this section.
        sections.append({
            "ds_number": ds_number,
            "start_index": start,
            "end_index": end,
            "lines": section_lines,
            "pump_ids": pump_ids,
        })

    return sections


def get_amendment_row_context(
    source_lines: list, line_index: int
) -> tuple[list, bool]:
    """
    Isolate the numbered amendment row containing a pump reference.
    This prevents values from a different row in the same corrigendum
    from being assigned to the current pump.
    """
    page_indices = indices_for_location(source_lines, line_index)
    if not page_indices:
        return [source_lines[line_index]], False

    position = page_indices.index(line_index)

    preceding_rows = [
        p for p in range(position + 1)
        if ROW_NUMBER_REGEX.match(source_lines[page_indices[p]]["text"])
    ]
    if not preceding_rows:
        return [source_lines[line_index]], False

    start_position = preceding_rows[-1]
    following_rows = [
        p for p in range(position + 1, len(page_indices))
        if ROW_NUMBER_REGEX.match(source_lines[page_indices[p]]["text"])
    ]
    end_position = following_rows[0] if following_rows else len(page_indices)

    selected = [source_lines[i] for i in page_indices[start_position:end_position]]
    context_text = "\n".join(item["text"] for item in selected)

    # Require the row itself to explicitly identify the current pump family/tag.
    has_pump_reference = any(item.get("pump_id") for item in identify_pumps(context_text))
    return selected, has_pump_reference


def extract_regular_context(
    source_lines: list, line_index: int, before: int = 5, after: int = 5
) -> tuple[list, str, bool]:
    location = source_lines[line_index]["location"]
    indices = indices_for_location(source_lines, line_index)

    if "page_number" in location and indices:
        return [source_lines[i] for i in indices], "complete_page", True

    if "image_line_number" in location and indices:
        return [source_lines[i] for i in indices], "complete_image_ocr", True

    if "sheet_name" in location and indices:
        position = indices.index(line_index)
        selected = indices[max(0, position-before):position+after+1]
        return [source_lines[i] for i in selected], "nearby_excel_rows", False

    start = max(0, line_index - before)
    end = min(len(source_lines), line_index + after + 1)
    return source_lines[start:end], "nearby_fallback", False


def add_reference(pump_records: dict, pump_id: str, reference: dict) -> None:
    record = pump_records[pump_id]
    record["pump_id"] = pump_id
    if reference not in record["source_references"]:
        record["source_references"].append(reference)


def _description_tokens(value: str) -> set[str]:
    ignored = {"pump", "motor", "valve", "compressor", "blower", "fan", "filter", "tank", "pipe", "instrument", "equipment", "unit", "the", "and", "for", "with", "qty", "quantity", "standby"}
    words = re.findall(r"[a-z]{3,}", (value or "").lower())
    return {word for word in words if word not in ignored}


def _descriptions_conflict(first: str, second: str) -> bool:
    first_tokens, second_tokens = _description_tokens(first), _description_tokens(second)
    if not first_tokens or not second_tokens:
        return False
    overlap = len(first_tokens & second_tokens) / len(first_tokens | second_tokens)
    return overlap < 0.25


def analyze_tender_folder(folder_path: str) -> dict:
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise ValueError("Invalid tender document folder.")

    pump_records = defaultdict(
        lambda: {"pump_id": None, "source_references": []}
    )
    equipment_records = {}
    processed_documents = []
    failed_documents = []
    processed_extractions = {}

    files = sorted(
        path for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )

    for file_path in files:
        try:
            result = process_document(str(file_path))
            if result.get("processing_status") == "failed":
                failed_documents.append({
                    "filename": file_path.name,
                    "status": "failed",
                    "error": result.get("error", "Document extraction failed"),
                    "ocr_attempted": file_path.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"},
                    "ocr_status": "failed" if file_path.suffix.lower() in {".png", ".jpg", ".jpeg"} else "unknown",
                })
                continue
            processed_extractions[file_path.name] = result.get("extraction_result", {})
            source_lines = extract_source_lines(result)
            source_role = get_source_role(file_path.name)
            source_text = "\n".join(item["text"] for item in source_lines)
            for item in discover_equipment(source_text):
                line_index = item["source_line"] - 1
                if not 0 <= line_index < len(source_lines):
                    continue
                source_line = source_lines[line_index]
                location = source_line["location"]
                if "page_number" in location:
                    context_lines = [item for item in source_lines if item["location"].get("page_number") == location["page_number"]]
                elif "sheet_name" in location:
                    context_lines = [item for item in source_lines if item["location"].get("sheet_name") == location["sheet_name"] and abs(item["location"].get("row_number", 0) - location.get("row_number", 0)) <= 2]
                else:
                    context_lines = [source_line]
                equipment_key = (
                    f"{item['equipment_type']}:{item['equipment_id']}"
                    if item.get("equipment_id")
                    else f"{file_path.name}:{item['equipment_type']}:line:{item['source_line']}"
                )
                identity_conflict = False
                if equipment_key in equipment_records and _descriptions_conflict(equipment_records[equipment_key].get("description", ""), item.get("description", "")):
                    equipment_key = f"{equipment_key}:{file_path.name}:line:{item['source_line']}"
                    identity_conflict = True
                record = equipment_records.setdefault(equipment_key, {
                    **item,
                    "identity_conflict": identity_conflict,
                    "needs_review": item.get("needs_review", False) or identity_conflict,
                    "source_references": [],
                })
                reference = {
                    "filename": file_path.name,
                    "source_role": source_role,
                    "location": source_line["location"],
                    "source_text": source_line["text"],
                    "ocr_used": bool(source_line.get("ocr_used")),
                    "context": [{"text": context_item["text"], "location": context_item["location"]} for context_item in context_lines],
                    "context_scope": "complete_page" if "page_number" in location else "nearby_excel_rows" if "sheet_name" in location else "single_source_line",
                    "context_complete": "page_number" in location,
                    "confidence_score": item["confidence_score"],
                    "matched_by": item["matched_by"],
                }
                if reference not in record["source_references"]:
                    record["source_references"].append(reference)

            # First, create authoritative references from actual DS sections.
            # Pump tags are read from each section itself, not inferred from
            # the DS index page or hardcoded page numbers.
            data_sheet_sections = (
                find_data_sheet_sections(source_lines)
                if file_path.suffix.lower() == ".pdf"
                and source_role == "tender_source"
                else []
            )

            ds_line_indices = set()
            for section in data_sheet_sections:
                ds_line_indices.update(
                    range(section["start_index"], section["end_index"])
                )
                if not section["pump_ids"]:
                    continue

                heading_line = source_lines[section["start_index"]]
                for pump_id in section["pump_ids"]:
                    reference = make_reference(
                        filename=file_path.name,
                        source_role=source_role,
                        source_line=heading_line,
                        context_lines=section["lines"],
                        context_scope="data_sheet_section",
                        context_complete=True,
                        data_sheet_number=section["ds_number"],
                        matched_by="data_sheet_tag_mapping",
                    )
                    add_reference(pump_records, pump_id, reference)

            # Process pump mentions in other sources (drawings, annexures,
            # amendments, spreadsheets). Skip ordinary mentions inside a
            # detected DS section because those are already represented above.
            matches = identify_pumps(source_text)
            for match in matches:
                raw_pump_id = match.get("pump_id")
                if not raw_pump_id:
                    continue
                pump_id = canonical_pump_id(raw_pump_id)
                line_index = match["source_line"] - 1
                if not 0 <= line_index < len(source_lines):
                    continue

                if line_index in ds_line_indices:
                    continue

                source_line = source_lines[line_index]

                if source_role == "amendment":
                    context_lines, row_is_scoped = get_amendment_row_context(
                        source_lines, line_index
                    )
                    scope = "numbered_amendment_row" if row_is_scoped else "nearby_fallback"
                    complete = row_is_scoped
                else:
                    context_lines, scope, complete = extract_regular_context(
                        source_lines, line_index
                    )

                reference = make_reference(
                    filename=file_path.name,
                    source_role=source_role,
                    source_line=source_line,
                    context_lines=context_lines,
                    context_scope=scope,
                    context_complete=complete,
                    matched_by=match.get("matched_by"),
                )
                add_reference(pump_records, pump_id, reference)

            processed_documents.append({
                "filename": file_path.name,
                "file_type": file_path.suffix.lower(),
                "status": result.get("processing_status", "completed"),
                "extracted_lines": len(source_lines),
                "pump_matches": len(matches),
                "data_sheet_sections": len(data_sheet_sections),
                "ocr_attempted": processed_extractions[file_path.name].get("ocr_attempted", False),
                "ocr_status": processed_extractions[file_path.name].get("ocr_status", "not_needed"),
                "ocr_pages_processed": processed_extractions[file_path.name].get("ocr_pages_processed", 0),
                "ocr_pages_failed": processed_extractions[file_path.name].get("ocr_pages_failed", 0),
                "ocr_error": processed_extractions[file_path.name].get("ocr_error"),
                "pages_requiring_review": processed_extractions[file_path.name].get("ocr_quality", {}).get("pages_requiring_review", []),
            })

        except Exception as error:
            failed_documents.append({
                "filename": file_path.name,
                "error": str(error),
            })

    pumps = sorted(
        pump_records.values(), key=lambda item: item["pump_id"]
    )

    known_equipment_ids = {record.get("equipment_id") for record in equipment_records.values() if record.get("equipment_id")}
    for record in equipment_records.values():
        record["related_equipment"] = [
            relation for relation in record.get("related_equipment", [])
            if relation.get("equipment_id") in known_equipment_ids and relation.get("equipment_id") != record.get("equipment_id")
        ]

    return {
        "total_documents": len(files),
        "processed_documents": len(processed_documents),
        "failed_documents": len(failed_documents),
        "unique_pump_ids": len(pumps),
        "pumps": pumps,
        "equipment": list(equipment_records.values()),
        "document_status": processed_documents,
        "processed_extractions": processed_extractions,
        "errors": failed_documents,
    }
