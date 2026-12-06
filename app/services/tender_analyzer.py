
import re
from pathlib import Path
from collections import defaultdict

from app.services.document_processor import process_document
from app.services.pump_extractor import identify_pumps


# ---------------------------------------------------------
# 1. CONFIGURATION AND REGULAR EXPRESSIONS
# ---------------------------------------------------------

SUPPORTED_EXTENSIONS = {
    ".pdf", ".xlsx", ".png", ".jpg", ".jpeg"
}

PUMP_ID_REGEX = re.compile(
    r"\b(?:RWP|CWP|BWP|DP|SDP|FFP)[-\s]?\d{3}\b",
    re.IGNORECASE,
)

DATA_SHEET_HEADING_REGEX = re.compile(
    r"\bDATA\s*SHEET\s*(?:NO\.?\s*)?(DS[-\s]?\d{2})\b",
    re.IGNORECASE,
)

DS_CODE_REGEX = re.compile(
    r"\bDS[-\s]?(\d{2})\b",
    re.IGNORECASE,
)

PUMP_CANONICAL_REGEX = re.compile(
    r"\b(RWP|CWP|BWP|DP|SDP|FFP)[-\s]?(\d{3})\b",
    re.IGNORECASE,
)

ROW_NUMBER_REGEX = re.compile(r"^\s*(\d{1,2})\s*$")


# ---------------------------------------------------------
# 2. PUMP ID NORMALIZATION
# ---------------------------------------------------------

def canonical_pump_id(value: str) -> str:

    match = PUMP_CANONICAL_REGEX.search(value or "")

    if not match:
        return (value or "").upper().replace(" ", "-")

    return f"{match.group(1).upper()}-{match.group(2)}"


# ---------------------------------------------------------
# 3. IDENTIFY DOCUMENT SOURCE TYPE
# ---------------------------------------------------------

def get_source_role(filename: str) -> str:

    name = filename.lower()

    if (
        "corrigendum" in name
        or "addendum" in name
        or "amendment" in name
    ):
        return "amendment"

    if "annex f" in name:
        return "reference_only"

    return "tender_source"


# ---------------------------------------------------------
# 4. FLATTEN DOCUMENT EXTRACTION RESULTS
# ---------------------------------------------------------

def extract_source_lines(result: dict) -> list:
    """
    Convert PDF, Excel and image extraction output
    into a common line-based structure.

    Preserve original page, sheet and row information.
    """

    extraction = result.get("extraction_result", {})

    lines = []

    # PDF DOCUMENTS
    if "pages" in extraction:

        for page in extraction["pages"]:

            for line in page.get("text", "").splitlines():

                if line.strip():

                    lines.append({
                        "text": line.strip(),
                        "location": {
                            "page_number": page["page_number"]
                        },
                    })

    # EXCEL DOCUMENTS
    elif "sheets" in extraction:

        for sheet in extraction["sheets"]:

            for row in sheet.get("rows", []):

                row_text = " | ".join(
                    str(value)
                    for value in row.get("values", [])
                    if value is not None
                ).strip()

                if row_text:

                    lines.append({
                        "text": row_text,
                        "location": {
                            "sheet_name": sheet["sheet_name"],
                            "row_number": row["row_number"],
                        },
                    })

    # IMAGE DOCUMENTS
    elif "extracted_text" in extraction:

        for line_number, line in enumerate(
            extraction.get("extracted_text", "").splitlines(),
            start=1
        ):

            if line.strip():

                lines.append({
                    "text": line.strip(),
                    "location": {
                        "image_line_number": line_number
                    },
                })

    return lines


# ---------------------------------------------------------
# 5. FIND LINES BELONGING TO SAME PAGE OR SHEET
# ---------------------------------------------------------

def indices_for_location(
    source_lines: list,
    line_index: int
) -> list:

    if not 0 <= line_index < len(source_lines):
        return []

    location = source_lines[line_index]["location"]

    if "page_number" in location:

        key = "page_number"
        value = location["page_number"]

    elif "sheet_name" in location:

        key = "sheet_name"
        value = location["sheet_name"]

    elif "image_line_number" in location:

        return [
            i
            for i, item in enumerate(source_lines)
            if "image_line_number" in item["location"]
        ]

    else:

        return [line_index]

    return [
        i
        for i, item in enumerate(source_lines)
        if item["location"].get(key) == value
    ]


# ---------------------------------------------------------
# 6. CREATE SOURCE REFERENCE
# ---------------------------------------------------------

def make_reference(
    filename: str,
    source_role: str,
    source_line: dict,
    context_lines: list,
    context_scope: str,
    context_complete: bool,
    **extra
) -> dict:

    reference = {

        "filename": filename,

        "source_role": source_role,

        "location": source_line["location"],

        "source_text": source_line["text"],

        "context": [
            {
                "text": item["text"],
                "location": item["location"],
            }
            for item in context_lines
        ],

        "context_scope": context_scope,

        "context_complete": context_complete,

        "requires_review": (
            source_role == "reference_only"
            or not context_complete
        ),
    }

    reference.update(extra)

    return reference


# ---------------------------------------------------------
# 7. FIND DATA SHEET SECTIONS
# ---------------------------------------------------------

def find_data_sheet_sections(source_lines: list) -> list:
    """
    Dynamically identify data sheet sections.

    Each section starts at a DS heading and ends before
    the next DS heading.

    Pump IDs are extracted from each section.
    """

    heading_positions = []

    for index, item in enumerate(source_lines):

        match = DATA_SHEET_HEADING_REGEX.search(
            item["text"]
        )

        if match:

            ds_match = DS_CODE_REGEX.search(
                match.group(1)
            )

            if ds_match:

                heading_positions.append(
                    (
                        index,
                        f"DS-{ds_match.group(1)}"
                    )
                )

    sections = []

    for position, (start, ds_number) in enumerate(
        heading_positions
    ):

        if position + 1 < len(heading_positions):

            end = heading_positions[position + 1][0]

        else:

            end = len(source_lines)

        section_lines = source_lines[start:end]

        section_text = "\n".join(
            item["text"]
            for item in section_lines
        )

        pump_ids = sorted({
            canonical_pump_id(match.group(0))
            for match in PUMP_ID_REGEX.finditer(section_text)
        })

        sections.append({

            "ds_number": ds_number,

            "start_index": start,

            "end_index": end,

            "lines": section_lines,

            "pump_ids": pump_ids,

        })

    return sections


# ---------------------------------------------------------
# 8. ISOLATE CORRIGENDUM ROWS
# ---------------------------------------------------------

def get_amendment_row_context(
    source_lines: list,
    line_index: int
) -> tuple:
    """
    Isolate the numbered amendment row containing a pump ID.

    Prevents one pump group's amendments from being assigned
    to another pump group.
    """

    page_indices = indices_for_location(
        source_lines,
        line_index
    )

    if not page_indices:

        return [source_lines[line_index]], False

    position = page_indices.index(line_index)

    preceding_rows = [

        p

        for p in range(position + 1)

        if ROW_NUMBER_REGEX.match(
            source_lines[page_indices[p]]["text"]
        )

    ]

    if not preceding_rows:

        return [source_lines[line_index]], False

    start_position = preceding_rows[-1]

    following_rows = [

        p

        for p in range(position + 1, len(page_indices))

        if ROW_NUMBER_REGEX.match(
            source_lines[page_indices[p]]["text"]
        )

    ]

    if following_rows:

        end_position = following_rows[0]

    else:

        end_position = len(page_indices)

    selected = [

        source_lines[i]

        for i in page_indices[
            start_position:end_position
        ]

    ]

    context_text = "\n".join(
        item["text"]
        for item in selected
    )

    has_pump_reference = bool(
        PUMP_ID_REGEX.search(context_text)
    )

    return selected, has_pump_reference


# ---------------------------------------------------------
# 9. EXTRACT REGULAR DOCUMENT CONTEXT
# ---------------------------------------------------------

def extract_regular_context(
    source_lines: list,
    line_index: int,
    before: int = 5,
    after: int = 5
) -> tuple:

    location = source_lines[line_index]["location"]

    indices = indices_for_location(
        source_lines,
        line_index
    )

    # PDF: complete page
    if "page_number" in location and indices:

        return (
            [source_lines[i] for i in indices],
            "complete_page",
            True
        )

    # Image: complete OCR content
    if "image_line_number" in location and indices:

        return (
            [source_lines[i] for i in indices],
            "complete_image_ocr",
            True
        )

    # Excel: nearby rows
    if "sheet_name" in location and indices:

        position = indices.index(line_index)

        selected = indices[
            max(0, position - before):
            position + after + 1
        ]

        return (
            [source_lines[i] for i in selected],
            "nearby_excel_rows",
            False
        )

    start = max(0, line_index - before)

    end = min(
        len(source_lines),
        line_index + after + 1
    )

    return (
        source_lines[start:end],
        "nearby_fallback",
        False
    )


# ---------------------------------------------------------
# 10. ADD REFERENCES TO PUMP RECORD
# ---------------------------------------------------------

def add_reference(
    pump_records: dict,
    pump_id: str,
    reference: dict
) -> None:

    record = pump_records[pump_id]

    record["pump_id"] = pump_id

    if reference not in record["source_references"]:

        record["source_references"].append(
            reference
        )


# ---------------------------------------------------------
# 11. MAIN TENDER ANALYSIS FUNCTION
# ---------------------------------------------------------

def analyze_tender_folder(folder_path: str) -> dict:
    """
    Process every supported document in a tender folder.

    Identify pump IDs, associate data sheets, isolate
    amendments and preserve source traceability.
    """

    folder = Path(folder_path)

    if not folder.exists() or not folder.is_dir():

        raise ValueError(
            f"Invalid tender folder: {folder_path}"
        )

    pump_records = defaultdict(
        lambda: {
            "pump_id": None,
            "source_references": [],
        }
    )

    processed_documents = []

    failed_documents = []

    files = sorted(

        path

        for path in folder.iterdir()

        if (
            path.is_file()
            and path.suffix.lower() in SUPPORTED_EXTENSIONS
        )

    )

    # PROCESS EACH DOCUMENT
    for file_path in files:

        try:

            result = process_document(
                str(file_path)
            )

            # IMPORTANT:
            # Accept both statuses because the document
            # processor returns "completed" in this project.
            processing_status = result.get(
                "processing_status"
            )

            if processing_status not in (
                "success",
                "completed"
            ):

                failed_documents.append({

                    "filename": file_path.name,

                    "error": result.get(
                        "error",
                        f"Unexpected processing status: {processing_status}"
                    ),

                })

                continue

            source_lines = extract_source_lines(result)

            source_role = get_source_role(
                file_path.name
            )

            source_text = "\n".join(
                item["text"]
                for item in source_lines
            )

            # Detect formal data sheets in main tender PDF.
            data_sheet_sections = (

                find_data_sheet_sections(source_lines)

                if (
                    file_path.suffix.lower() == ".pdf"
                    and source_role == "tender_source"
                )

                else []

            )

            ds_line_indices = set()

            # ASSOCIATE DATA SHEETS WITH PUMPS
            for section in data_sheet_sections:

                ds_line_indices.update(
                    range(
                        section["start_index"],
                        section["end_index"]
                    )
                )

                if not section["pump_ids"]:
                    continue

                heading_line = source_lines[
                    section["start_index"]
                ]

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

                    add_reference(
                        pump_records,
                        pump_id,
                        reference
                    )

            # DETECT PUMP MENTIONS
            matches = identify_pumps(source_text)

            for match in matches:

                raw_pump_id = match.get("pump_id")

                if not raw_pump_id:
                    continue

                pump_id = canonical_pump_id(
                    raw_pump_id
                )

                source_line_number = match.get(
                    "source_line"
                )

                if source_line_number is None:
                    continue

                line_index = source_line_number - 1

                if not 0 <= line_index < len(source_lines):
                    continue

                # Do not duplicate ordinary mentions
                # already captured in formal data sheets.
                if line_index in ds_line_indices:
                    continue

                source_line = source_lines[line_index]

                # AMENDMENT PROCESSING
                if source_role == "amendment":

                    (
                        context_lines,
                        row_is_scoped
                    ) = get_amendment_row_context(
                        source_lines,
                        line_index
                    )

                    scope = (
                        "numbered_amendment_row"
                        if row_is_scoped
                        else "nearby_fallback"
                    )

                    complete = row_is_scoped

                else:

                    (
                        context_lines,
                        scope,
                        complete
                    ) = extract_regular_context(
                        source_lines,
                        line_index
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

                add_reference(
                    pump_records,
                    pump_id,
                    reference
                )

            # DOCUMENT SUCCESS
            processed_documents.append({

                "filename": file_path.name,

                "file_type": file_path.suffix.lower(),

                "processing_status": "completed",

                "extracted_lines": len(source_lines),

                "pump_matches": len(matches),

                "data_sheet_sections": len(data_sheet_sections),

            })

        except Exception as error:

            failed_documents.append({

                "filename": file_path.name,

                "error": str(error),

            })

    # SORT PUMP RECORDS
    pumps = sorted(
        pump_records.values(),
        key=lambda item: item["pump_id"]
    )

    # FINAL OUTPUT
    return {

        "total_documents": len(files),

        "processed_documents": len(
            processed_documents
        ),

        "failed_documents": len(
            failed_documents
        ),

        "unique_pump_ids": len(pumps),

        "pumps": pumps,

        "document_status": processed_documents,

        "errors": failed_documents,

    }
