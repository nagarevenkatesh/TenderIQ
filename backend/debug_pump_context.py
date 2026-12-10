"""Inspect pump source scope for an arbitrary authorized tender pack."""
import os
from app.services.tender_analyzer import analyze_tender_folder


def main():
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    for pump in analyze_tender_folder(folder)["pumps"]:
        print(f"\n{pump['pump_id'] or 'Unidentified pump'}")
        for reference in pump["source_references"]:
            print(reference["filename"], reference["source_role"], reference["location"])
            print("Scope:", reference.get("context_scope"), "Complete:", reference.get("context_complete"))
            for line in reference.get("context", []):
                print(line.get("text", ""))


if __name__ == "__main__":
    main()
