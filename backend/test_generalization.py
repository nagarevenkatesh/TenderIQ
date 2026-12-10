"""Synthetic cases for unseen tags, equipment types, and clause meanings."""
from app.services.pump_extractor import discover_equipment, identify_pumps
from app.services.clause_classifier import classify_clause


def test_unknown_pump_tags_are_contextual_and_not_prefix_allowlisted():
    text = """P-101 | Transfer pump | 45 m3/h at 32 m head
PU-01 - standby pump
PMP/01 — dosing pump
101-P-01 Submersible wastewater pump
AB-11 Air blower
VLV-10 isolation valve
PKG-2 chemical dosing skid"""
    equipment = discover_equipment(text)
    pumps = [item for item in equipment if item["equipment_type"] == "pump"]
    assert {item["equipment_id"] for item in pumps} == {"P-101", "PU-01", "PMP-01", "101-P-01"}
    assert {item["equipment_type"] for item in equipment} >= {"pump", "blower", "valve", "other"}
    assert len(identify_pumps(text)) == 4


def test_description_only_equipment_is_kept_for_review():
    item = identify_pumps("A horizontal split case pump shall be installed.")[0]
    assert item["pump_id"] is None
    assert item["equipment_type"] == "pump"
    assert item["needs_review"] is True


def test_tags_without_equipment_context_are_not_false_pumps():
    assert identify_pumps("P-101 AB-11 VLV-10 101-P-01") == []


def test_range_expands_generic_ids_without_sample_prefixes():
    pumps = identify_pumps("Transfer pumps P-21 to P-23")
    assert {item["pump_id"] for item in pumps} == {"P-21", "P-22", "P-23"}


def test_tender_pack_can_contain_no_pumps():
    equipment = discover_equipment("Provide two compressors and three storage tanks.")
    assert equipment
    assert identify_pumps("Provide two compressors and three storage tanks.") == []


def test_shall_obligations_receive_different_criticality_from_consequences():
    security = classify_clause("The bidder shall submit EMD with the offer; failure will cause rejection.")
    reports = classify_clause("The supplier shall submit routine monthly progress reports.")
    assert security["obligation"] == reports["obligation"] == "mandatory"
    assert security["criticality"] == "critical"
    assert reports["criticality"] == "low"
    assert "eligibility" in security["reason"] or "bid security" in security["reason"]


def test_obligation_detector_handles_negation_and_conditions():
    assert classify_clause("The contractor shall not use asbestos.")["obligation"] == "prohibited"
    assert classify_clause("If applicable, the bidder shall provide a local permit.")["obligation"] == "conditional"
    assert classify_clause("A site visit may be arranged.")["obligation"] == "optional"
