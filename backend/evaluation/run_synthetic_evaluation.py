"""Reproducible smoke evaluation on fictional unseen-style clauses and tags."""
import argparse
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.clause_classifier import classify_clause
from app.services.pump_extractor import discover_equipment, identify_pumps
from app.services.technical_requirement_extractor import find_requirement_candidates
from app.services.ocr_service import configure_tesseract


EQUIPMENT_TEXT = """P-101 | transfer pump
PU-02 dosing pump
101-M-04 electric motor
XV/08 isolation valve
AC-3 compressor
AB-2 blower
EF-17 exhaust fan
SF-9 strainer filter
TK-22 storage tank
PT-4 pressure transmitter
PKG-2 chemical dosing skid
"""
EXPECTED_EQUIPMENT = {
    ("P-101", "pump"), ("PU-02", "pump"), ("101-M-04", "motor"),
    ("XV-08", "valve"), ("AC-3", "compressor"), ("AB-2", "blower"),
    ("EF-17", "fan"), ("SF-9", "filter"), ("TK-22", "tank"), ("PT-4", "instrumentation"),
    ("PKG-2", "other"),
}
TECHNICAL_TEXT = (
    "Rated flow: 45 m3/h; rated head: 35 m; motor power: 7.5 kW; "
    "voltage: 415 V; frequency: 50 Hz; material of construction: stainless steel; "
    "dimensions: 100 x 80 x 250 mm; standard: ISO 5199; performance tests shall be conducted."
)
EXPECTED_TECHNICAL = {
    "flow_capacity", "rated_head", "power", "voltage", "frequency",
    "material_of_construction", "dimensions", "standard", "testing_requirement",
}
CLAUSES = [
    ("Bidder shall submit EMD; failure causes rejection.", "critical", "mandatory"),
    ("Supplier shall meet guaranteed performance at rated duty point.", "high", "mandatory"),
    ("Contractor shall provide delivery within eight weeks.", "medium", "mandatory"),
    ("The document describes the general procurement background.", "low", "informational"),
    ("The contractor shall not use restricted material.", "low", "prohibited"),
    ("If applicable, the bidder shall submit a local permit.", "low", "conditional"),
]


def binary_metrics(expected, predicted):
    true_positive = len(expected & predicted)
    false_positive = len(predicted - expected)
    false_negative = len(expected - predicted)
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4), "tp": true_positive, "fp": false_positive, "fn": false_negative}


def evaluate():
    discovered = discover_equipment(EQUIPMENT_TEXT)
    predicted_equipment = {(item.get("equipment_id"), item["equipment_type"]) for item in discovered if item.get("equipment_id")}
    requirements = find_requirement_candidates(TECHNICAL_TEXT)
    predicted_requirements = set(requirements)
    criticality_rows = [{"text": text, "expected": expected, "predicted": classify_clause(text)["criticality"]} for text, expected, _ in CLAUSES]
    obligation_rows = [{"text": text, "expected": obligation, "predicted": classify_clause(text)["obligation"]} for text, _, obligation in CLAUSES]
    tesseract = configure_tesseract()
    ocr_result = {"status": "not_measured", "reason": tesseract.get("error")}
    if tesseract.get("available"):
        from PIL import Image, ImageDraw, ImageFont
        from app.services.ocr_service import extract_image_text
        image = Image.new("RGB", (900, 180), "white")
        draw = ImageDraw.Draw(image)
        draw.text((20, 55), "Synthetic OCR check P-101 pump", fill="black", font=ImageFont.load_default())
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as stream:
            path = Path(stream.name)
        try:
            image.rotate(90, expand=True).save(path)
            ocr = extract_image_text(str(path))
            recognized = "p-101" in ocr["text"].lower()
            ocr_result = {"status": "measured", "success_rate": 1.0 if recognized else 0.0, "pages_processed": 1, "rotation_selected": ocr.get("ocr_rotation"), "text_detected": bool(ocr["text"])}
        finally:
            path.unlink(missing_ok=True)
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": "small synthetic evaluation fixture (not an independent tender pack)",
        "equipment_detection": binary_metrics(EXPECTED_EQUIPMENT, predicted_equipment),
        "pump_false_positive_check": {"no_pump_pack_detected": len(identify_pumps("Provide one compressor and two storage tanks.")) == 0},
        "technical_requirement_detection": binary_metrics(EXPECTED_TECHNICAL, predicted_requirements),
        "criticality_classification": {"accuracy": round(sum(row["expected"] == row["predicted"] for row in criticality_rows) / len(criticality_rows), 4), "cases": criticality_rows},
        "obligation_classification": {"accuracy": round(sum(row["expected"] == row["predicted"] for row in obligation_rows) / len(obligation_rows), 4), "cases": obligation_rows},
        "ocr_success_rate": ocr_result,
        "commercial_requirement_extraction_accuracy": "not measured by this unit evaluation",
        "source_traceability_accuracy": "not measured by this unit evaluation",
        "coverage": ["unfamiliar tag shapes", "pump, motor, valve, compressor, blower, fan, filter, tank, instrumentation and other", "unidentified pump unit test", "no-pump pack", "flow/head/power/voltage/frequency/material/dimension/standard/testing patterns", "mandatory, prohibited and conditional clauses", "rotated synthetic OCR when runtime dependencies are available"],
        "known_limits": ["Small synthetic cases do not estimate performance on real procurement documents.", "Tables, multi-corrigendum precedence, scanned PDF extraction, and Excel provenance require integration validation with dependencies installed.", "Rule-based confidence scores are heuristic evidence weights, not probabilities."],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate()
    serialized = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
