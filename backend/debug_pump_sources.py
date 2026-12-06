
from app.services.tender_analyzer import analyze_tender_folder

TENDER_FOLDER = (
    r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack"
    r"\tender_01"
)

targets = [
    "CWP-201",
    "CWP-202",
    "DP-401",
    "DP-402",
    "RWP-101",
    "FFP-601",
]

result = analyze_tender_folder(TENDER_FOLDER)

for pump in result["pumps"]:

    if pump["pump_id"] not in targets:
        continue

    print("\n" + "=" * 70)
    print("PUMP:", pump["pump_id"])
    print("=" * 70)

    for reference in pump.get("source_references", []):

        print("\nFILE:", reference.get("filename"))
        print("ROLE:", reference.get("source_role"))
        print("SCOPE:", reference.get("context_scope"))

        print("SOURCE CONTEXT:")

        for line in reference.get("context", []):

            if isinstance(line, dict):
                print(line.get("text", ""))
            else:
                print(line)
