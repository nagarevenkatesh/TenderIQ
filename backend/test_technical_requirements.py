
from app.services.technical_requirement_extractor import (
    extract_all_pump_requirements,
    find_requirement_candidates,
)


def test_extract_all_pump_requirements():
    sample_tender = {
        "pumps": [
            {
                "pump_id": "PU-201",
                "source_references": [
                    {
                        "filename": "sample_tender.pdf",
                        "source_role": "tender_source",
                        "location": {"page_number": 10},
                        "source_text": "PU-201 rated head 68 m",
                        "context": [
                            {
                                "text": "Pump PU-201",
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

    assert pump["pump_id"] == "PU-201"
    assert len(pump["requirements"]) > 0

    extracted_text = " ".join(
        str(item.get("requirement", "")) + " " +
        str(item.get("value", "")) + " " +
        str(item.get("evidence_text", ""))
        for item in pump["requirements"]
    )

    assert "68" in extracted_text
    assert "45" in extracted_text


def test_general_technical_fields_keep_text_units_and_standards():
    candidates = find_requirement_candidates(
        "Voltage: 415 V; frequency: 50 Hz; material of construction: stainless steel; "
        "dimensions: 100 x 80 x 250 mm; standard: ISO 5199; performance tests shall be conducted."
    )
    assert candidates["voltage"][0]["value"] == {"value": "415", "unit": "V"}
    assert candidates["frequency"][0]["value"] == {"value": "50", "unit": "Hz"}
    assert candidates["material_of_construction"][0]["value"]["value"].lower().startswith("material of construction")
    assert candidates["dimensions"][0]["value"] == {"value": "100 x 80 x 250", "unit": "mm"}
    assert candidates["standard"][0]["value"]["value"] == "ISO 5199"
    assert "testing_requirement" in candidates
