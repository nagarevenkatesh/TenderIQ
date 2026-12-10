"""List discovered pump source references from an arbitrary tender pack."""
import os
from app.services.tender_analyzer import analyze_tender_folder


def main():
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    analysis = analyze_tender_folder(folder)
    for pump in analysis["pumps"]:
        print("\nPUMP:", pump.get("pump_id") or "Unidentified")
        for reference in pump.get("source_references", []):
            print(reference.get("filename"), reference.get("source_role"), reference.get("location"))
            print("Evidence:", reference.get("source_text", ""))


if __name__ == "__main__":
    main()
