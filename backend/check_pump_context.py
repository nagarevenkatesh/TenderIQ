"""Print all discovered pump evidence from TENDERIQ_DOCUMENTS_DIR."""
import os
from app.services.tender_analyzer import analyze_tender_folder


def main():
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    for pump in analyze_tender_folder(folder)["pumps"]:
        print(f"\nPUMP: {pump['pump_id'] or 'Unidentified'}")
        for reference in pump["source_references"]:
            print(reference["filename"], reference["location"], reference["source_text"])
            for item in reference.get("context", []):
                print("  ", item["location"], item["text"])


if __name__ == "__main__":
    main()
