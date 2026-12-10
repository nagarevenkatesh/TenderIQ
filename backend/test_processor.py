
from pathlib import Path
import os
from app.services.document_processor import process_document

def main():
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    folder_path = Path(folder)
    print("\nTENDERIQ DOCUMENT PROCESSOR CHECK")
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
                print("Pages:", extraction["total_pages"], "OCR:", extraction.get("ocr_status"))

            elif "sheets" in extraction:
                print("Sheets:", extraction["total_sheets"])

            elif "extracted_text" in extraction:
                print("Image OCR:", extraction.get("ocr", {}).get("ocr_status"))

        except Exception as error:
            print("Processing failed:", error)


if __name__ == "__main__":
    main()
