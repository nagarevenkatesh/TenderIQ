"""Manual analysis and requirement smoke check for an authorized folder."""
import os


def main():
    from app.services.tender_analyzer import analyze_tender_folder
    from app.services.technical_requirement_extractor import extract_all_pump_requirements
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    analysis = analyze_tender_folder(folder)
    result = extract_all_pump_requirements(analysis)
    print("Documents:", analysis["processed_documents"], "failed:", analysis["failed_documents"])
    print("Pumps:", result["total_pumps"], "requirements:", result["total_requirements"])
    for item in result["pump_requirements"]:
        print(item["pump_id"] or "Unidentified", item["requirements"])


if __name__ == "__main__":
    main()
