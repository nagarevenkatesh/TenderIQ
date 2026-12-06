
from pathlib import Path
from app.services.document_processor import process_document


folder_path = Path(
    r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack\tender_01"
)

print("\nTENDERIQ DOCUMENT PROCESSOR TEST")
print("=" * 60)

supported_extensions = {".pdf", ".xlsx", ".png", ".jpg", ".jpeg"}

for file_path in sorted(folder_path.iterdir()):

    if not file_path.is_file():
        continue

    if file_path.suffix.lower() not in supported_extensions:
        continue

    print(f"\nProcessing: {file_path.name}")

    try:
        result = process_document(str(file_path))

        print("Status:", result["processing_status"])
        print("Type:", result["file_type"])

        extraction = result["extraction_result"]

        if "pages" in extraction:
            print("Pages:", extraction["total_pages"])

        elif "sheets" in extraction:
            print("Sheets:", extraction["total_sheets"])

        elif "extracted_text" in extraction:
            print("Image text extracted successfully")

    except Exception as error:
        print("Processing failed:", error)
