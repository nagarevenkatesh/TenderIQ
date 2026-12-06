
from app.services.tender_analyzer import analyze_tender_folder

TENDER_FOLDER = (
    r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack"
    r"\tender_01"
)

analysis = analyze_tender_folder(TENDER_FOLDER)

TARGET_PUMPS = [
    "CWP-201",
    "DP-401",
    "RWP-101"
]

for pump in analysis["pumps"]:

    if pump["pump_id"] not in TARGET_PUMPS:
        continue

    print("\n" + "=" * 70)
    print("PUMP:", pump["pump_id"])
    print("=" * 70)

    for reference in pump["source_references"]:

        print("\nFILE:", reference["filename"])
        print("ROLE:", reference["source_role"])
        print("MATCH LINE:", reference["source_text"])
        print("LOCATION:", reference["location"])

        print("\n--- CAPTURED CONTEXT ---")

        for item in reference.get("context", []):
            print(item["location"], ":", item["text"])

        print("-" * 70)
