
import os

from app.services.tender_analyzer import analyze_tender_folder


folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")

if not folder:
    raise ValueError("Set TENDERIQ_DOCUMENTS_DIR first.")

result = analyze_tender_folder(folder)

target_pumps = [
    "RWP-101",
    "CWP-201",
    "BWP-301",
    "DP-401",
    "SDP-501",
    "FFP-601",
    "FFP-602",
    "FFP-603"
]

for pump in result["pumps"]:

    if pump["pump_id"] not in target_pumps:
        continue

    print("\n" + "=" * 70)
    print("PUMP:", pump["pump_id"])
    print("=" * 70)

    for reference in pump["source_references"]:

        print("\nFILE:", reference["filename"])
        print("SOURCE ROLE:", reference["source_role"])
        print("LOCATION:", reference["location"])
        print("CONTEXT SCOPE:", reference.get("context_scope"))
        print("CONTEXT COMPLETE:", reference.get("context_complete"))

        print("\n--- EXTRACTED CONTEXT ---")

        for item in reference["context"]:
            print(item["text"])

        print("\n" + "-" * 70)
