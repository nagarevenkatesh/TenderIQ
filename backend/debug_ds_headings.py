"""Inspect dynamically discovered equipment data-sheet headings."""
import os
from app.services.document_processor import process_document
from app.services.tender_analyzer import extract_source_lines, find_data_sheet_sections


def main():
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    for path in sorted(__import__("pathlib").Path(folder).glob("*.pdf")):
        result = process_document(str(path))
        lines = extract_source_lines(result)
        for section in find_data_sheet_sections(lines):
            print(path.name, section["ds_number"], section["lines"][0]["location"], section["pump_ids"])


if __name__ == "__main__":
    main()
