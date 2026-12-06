
from pathlib import Path

from app.services.document_processor import process_document
from app.services.tender_analyzer import extract_source_lines

folder = Path(
    r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack\tender_01"
)

pdf = folder / "NIT_Tender_Document_WTP45_Vol-I.pdf"

result = process_document(str(pdf))

if result.get("processing_status") not in ("success", "completed"):
    print("PDF PROCESSING FAILED:", result)
    raise SystemExit(1)

lines = extract_source_lines(result)

print("\n========== FIRE PUMP DATA SHEET SECTION ==========\n")

for i, item in enumerate(lines):
    page = item["location"].get("page_number", "?")

    if 1080 <= i <= 1300:
        print(f"Line {i} | Page {page}: {item['text']}")

print("\n========== FIRE PUMP IDENTIFIERS ==========\n")

for i, item in enumerate(lines):
    text = item["text"]

    if any(tag in text.upper() for tag in ["FFP-601", "FFP-602", "FFP-603"]):
        print(
            f"Line {i} | Page "
            f"{item['location'].get('page_number', '?')}: {text}"
        )
