"""Manual cross-document analysis smoke check; set folder explicitly."""
import os


def main():
    from app.services.tender_analyzer import analyze_tender_folder
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    result = analyze_tender_folder(folder)
    print("Documents:", result["total_documents"], "Processed:", result["processed_documents"], "Failed:", result["failed_documents"])
    print("Pumps:", result["unique_pump_ids"], "Equipment:", len(result.get("equipment", [])))
    for item in result.get("equipment", []):
        print(item["equipment_id"] or "Unidentified", item["equipment_type"], item["description"], item["source_references"])
    for error in result["errors"]:
        print("Processing error:", error)


if __name__ == "__main__":
    main()
