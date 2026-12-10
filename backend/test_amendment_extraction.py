"""Synthetic amendment extraction smoke check."""
from app.services.technical_requirement_extractor import apply_amendment_precedence, extract_requirements_from_reference


def test_unknown_tag_amendment_keeps_evidence_and_value_history():
    reference = {
        "filename": "Addendum_02.pdf",
        "source_role": "amendment",
        "location": {"page_number": 2},
        "source_text": "PMP/27 shall be supplied with revised rated head.",
        "context": [
            {"text": "PMP/27 shall be supplied with revised rated head."},
            {"text": "Rated head: 35 m"},
        ],
    }
    result = extract_requirements_from_reference(reference)
    assert result
    assert result[0]["requirement"] == "rated_head"
    assert result[0]["value"]["value"] == 35
    assert result[0]["source"]["location"]["page_number"] == 2


def test_multiple_unordered_amendments_remain_conflicts():
    items = [
        {"requirement": "rated_head", "value": {"value": 30}, "is_amended": True, "change_type": "amended", "review_status": "needs_verification", "source": {"filename": "Addendum_alpha.pdf"}},
        {"requirement": "rated_head", "value": {"value": 35}, "is_amended": True, "change_type": "amended", "review_status": "needs_verification", "source": {"filename": "Addendum_beta.pdf"}},
    ]
    result = apply_amendment_precedence(items)
    assert len(result) == 2
    assert all(item["change_type"] == "conflicting" and not item["is_amended"] for item in result)


def test_sequence_number_orders_amendments_without_discarding_history():
    items = [
        {"requirement": "rated_head", "value": {"value": 35}, "is_amended": True, "change_type": "amended", "review_status": "needs_verification", "source": {"filename": "Addendum_02.pdf"}},
        {"requirement": "rated_head", "value": {"value": 30}, "is_amended": True, "change_type": "amended", "review_status": "needs_verification", "source": {"filename": "Addendum_01.pdf"}},
    ]
    result = apply_amendment_precedence(items)
    assert len(result) == 2
    latest = next(item for item in result if item["source"]["filename"] == "Addendum_02.pdf")
    assert latest["superseded_values"] == [{"value": 30}]


if __name__ == "__main__":
    print(test_unknown_tag_amendment_keeps_evidence_and_value_history())
