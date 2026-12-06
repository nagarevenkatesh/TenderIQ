
from app.services.technical_requirement_extractor import (
    extract_all_pump_requirements
)


def test_extract_all_pump_requirements():
    sample_tender = {
        "pumps": [
            {
                "pump_id": "CWP-201",
                "source_references": [
                    {
                        "filename": "sample_tender.pdf",
                        "source_role": "tender_source",
                        "location": {"page_number": 10},
                        "source_text": "CWP-201 rated head 68 m",
                        "context": [
                            {
                                "text": "Pump CWP-201",
                                "location": {"page_number": 10}
                            },
                            {
                                "text": "Rated head: 68 m",
                                "location": {"page_number": 10}
                            },
                            {
                                "text": "Motor power: 45 kW",
                                "location": {"page_number": 10}
                            }
                        ],
                        "matched_by": "individual_id",
                        "requires_review": False
                    }
                ]
            }
        ]
    }

    result = extract_all_pump_requirements(sample_tender)

    assert result["total_pumps"] == 1
    assert result["total_requirements"] > 0
    assert len(result["pump_requirements"]) == 1

    pump = result["pump_requirements"][0]

    assert pump["pump_id"] == "CWP-201"
    assert len(pump["requirements"]) > 0

    extracted_text = " ".join(
        str(item.get("requirement", "")) + " " +
        str(item.get("value", "")) + " " +
        str(item.get("evidence_text", ""))
        for item in pump["requirements"]
    )

    assert "68" in extracted_text
    assert "45" in extracted_text
