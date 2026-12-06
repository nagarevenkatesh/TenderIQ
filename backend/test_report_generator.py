
from app.services.report_generator import (
    build_report_data,
    generate_pdf_report,
    generate_excel_report,
)


def test_report_generator_with_dynamic_tender_data(tmp_path):
    analysis = {
        "analysis_id": "test-analysis",
        "summary": {
            "processed_documents": 2,
        },
        "documents": {},
        "pumps": [
            {
                "pump_id": "NEW-PUMP-001",
                "requirements": [
                    {
                        "requirement": "rated_head",
                        "value": {"value": 50, "unit": "m"},
                        "evidence_text": "Rated head 50 m",
                        "source": {
                            "filename": "new_tender.pdf",
                            "location": {"page_number": 8},
                        },
                        "confidence": "high",
                        "review_status": "verified",
                        "is_amended": False,
                        "superseded_values": [],
                    }
                ],
            }
        ],
    }

    result = build_report_data(analysis)

    assert result["total_pumps"] == 1
    assert result["total_requirements"] == 1
    assert result["requirements"][0]["pump_id"] == "NEW-PUMP-001"

    pdf_path = generate_pdf_report(
        analysis,
        tmp_path / "test_report.pdf",
    )
    excel_path = generate_excel_report(
        analysis,
        tmp_path / "test_report.xlsx",
    )

    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0
    assert excel_path.exists()
    assert excel_path.stat().st_size > 0
