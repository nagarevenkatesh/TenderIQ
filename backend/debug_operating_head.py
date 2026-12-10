"""Print operating-head candidates from an arbitrary tender pack."""
import os
from app.services.tender_analyzer import analyze_tender_folder
from app.services.technical_requirement_extractor import extract_all_pump_requirements


def main():
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    result = extract_all_pump_requirements(analyze_tender_folder(folder))
    for equipment in result["pump_requirements"]:
        for item in equipment["requirements"]:
            if "head" in item["requirement"]:
                print(equipment.get("pump_id"), item["requirement"], item["value"], item["source"], item["evidence_text"])


if __name__ == "__main__":
    main()
