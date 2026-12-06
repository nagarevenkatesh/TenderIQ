
from app.services.tender_analyzer import analyze_tender_folder
from app.services.technical_requirement_extractor import (
    get_evidence_text,
    PATTERNS
)

TENDER_FOLDER = (
    r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack"
    r"\tender_01"
)

analysis = analyze_tender_folder(TENDER_FOLDER)

for pump in analysis["pumps"]:

    if pump["pump_id"] != "CWP-201":
        continue

    for reference in pump["source_references"]:

        if reference["source_role"] != "amendment":
            continue

        evidence = get_evidence_text(reference)

        print("\nACTUAL AMENDMENT EVIDENCE")
        print("=" * 60)
        print(repr(evidence))

        print("\nOPERATING HEAD MATCHES")
        print("=" * 60)

        matches = list(
            PATTERNS["operating_head"].finditer(evidence)
        )

        if not matches:
            print("No operating-head match found.")

        for match in matches:
            print("Matched text:", repr(match.group(0)))
            print("Values:", match.groups())
