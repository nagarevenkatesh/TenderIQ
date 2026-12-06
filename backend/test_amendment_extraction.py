
from app.services.technical_requirement_extractor import (
    extract_requirements_from_reference
)


# -------------------------------------------------
# CWP CORRIGENDUM TEST
# -------------------------------------------------

cwp_reference = {
    "filename": "Corrigendum_01_dt_01.12.2026.pdf",
    "source_role": "amendment",
    "location": {
        "page_number": 1
    },
    "source_text": "Pumps CWP-201 to 203",
    "context": [
        {"text": "Pumps CWP-201 to 203"},
        {"text": "Rated head: 68 m; Operating"},
        {"text": "head range: 64 m to 72 m"},
        {"text": "Rated head: 72 m; Operating"},
        {"text": "head range: 68 m to 76 m"}
    ],
    "requires_review": False
}


# -------------------------------------------------
# DP CORRIGENDUM TEST
# -------------------------------------------------

dp_reference = {
    "filename": "Corrigendum_01_dt_01.12.2026.pdf",
    "source_role": "amendment",
    "location": {
        "page_number": 1
    },
    "source_text": "Pumps DP-401 to 403",
    "context": [
        {"text": "Pumps DP-401 to 403"},
        {"text": "Capacity: 0 - 250 LPH"},
        {"text": "(adjustable)"},
        {"text": "Capacity: 0 - 315 LPH"},
        {"text": "(adjustable)"}
    ],
    "requires_review": False
}


print("\nCWP AMENDMENT EXTRACTION")
print("=" * 50)

cwp_results = extract_requirements_from_reference(
    cwp_reference
)

for item in cwp_results:

    print(item["requirement"])
    print("Current candidate:", item["value"])
    print("Previous value:", item["superseded_values"])
    print("Source:", item["source"])
    print()


print("\nDP AMENDMENT EXTRACTION")
print("=" * 50)

dp_results = extract_requirements_from_reference(
    dp_reference
)

for item in dp_results:

    print(item["requirement"])
    print("Current candidate:", item["value"])
    print("Previous value:", item["superseded_values"])
    print("Source:", item["source"])
    print()
