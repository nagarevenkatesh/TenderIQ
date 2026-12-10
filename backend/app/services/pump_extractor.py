"""Evidence-based equipment discovery for tender text.

Tag shapes are deliberately permissive and are only accepted when nearby text
supports an equipment interpretation. Confidence values are transparent rule
scores, not model probabilities.
"""
import re


EQUIPMENT_TERMS = {
    "pump": ("pump", "pumping", "pump-set", "pump set"),
    "motor": ("motor", "electric motor", "induction motor", "drive motor"),
    "valve": ("valve", "gate valve", "butterfly valve", "check valve"),
    "compressor": ("compressor", "air compressor"),
    "blower": ("blower", "air blower"),
    "fan": ("fan", "exhaust fan", "ventilation fan"),
    "filter": ("filter", "strainer"),
    "tank": ("tank", "vessel", "reservoir"),
    "pipe": ("pipe", "pipeline", "piping"),
    "instrumentation": ("instrument", "transmitter", "flow meter", "gauge", "sensor", "switch"),
    "other": ("skid", "package unit", "equipment assembly", "equipment item"),
}

# A general tag candidate. It is not an equipment type detector: context is
# required before a candidate can be returned as equipment.
TAG_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(?:\d{1,4}-[A-Z]{1,5}-\d{1,5}|"
    r"[A-Z]{1,8}[-/][A-Z0-9]{1,8}(?:[-/][A-Z0-9]{1,8})?|"
    r"[A-Z]{1,6}\d{1,5})(?![A-Za-z0-9])",
    re.I,
)
RANGE_PATTERN = re.compile(
    r"\b([A-Z]{1,8})[-\s]?(\d{1,5})\s*(?:to|through|[-–—])\s*(?:\1[-\s]?)?(\d{1,5})\b",
    re.I,
)
QUANTITY_PATTERN = re.compile(r"\b(?:quantity|qty|nos?\.?|number of)\s*[:=]?\s*(\d+)\b", re.I)


def _equipment_type(text: str):
    lowered = text.lower()
    matches = [(kind, terms) for kind, terms in EQUIPMENT_TERMS.items()
               if any(term in lowered for term in terms)]
    # Exact/longer phrases first; an explicit equipment noun takes precedence.
    if not matches:
        return None
    matches.sort(key=lambda item: max(map(len, item[1])), reverse=True)
    return matches[0][0]


def _candidate_ids(line: str):
    identifiers = []
    unit_tokens = {"M2", "M3", "MM", "CM", "KM", "KW", "KVA", "HZ", "RPM", "LPS", "LPM", "LPH", "DN80", "IP55", "IP65"}
    for match in TAG_PATTERN.finditer(line):
        value = match.group(0).upper().replace("/", "-")
        if any(char.isdigit() for char in value) and value.replace("-", "") not in unit_tokens:
            identifiers.append(value)
    for match in RANGE_PATTERN.finditer(line):
        prefix, first, last = match.groups()
        start, end = int(first), int(last)
        if start <= end and end - start <= 100:
            width = max(len(first), len(last))
            identifiers.extend(f"{prefix.upper()}-{number:0{width}d}" for number in range(start, end + 1))
    return list(dict.fromkeys(identifiers))


def discover_equipment(text: str) -> list[dict]:
    """Return equipment supported by descriptions, specifications, or tags."""
    lines = (text or "").splitlines()
    found = {}
    for index, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        context = " ".join(lines[max(0, index - 1):min(len(lines), index + 2)]).strip()
        kind = _equipment_type(line) or _equipment_type(context)
        if not kind:
            continue

        ids = _candidate_ids(line)
        # A tag can be on an adjacent line in equipment schedules. Keep that
        # relation only when the adjacent line is itself tag-like and close.
        if not ids:
            for nearby in (lines[index - 1] if index else "", lines[index + 1] if index + 1 < len(lines) else ""):
                nearby_ids = _candidate_ids(nearby)
                if nearby_ids:
                    ids = nearby_ids
                    break

        description_evidence = [term for term in EQUIPMENT_TERMS[kind] if term in context.lower()]
        related_candidates = [candidate for candidate in _candidate_ids(context) if candidate not in ids]
        quantity_match = QUANTITY_PATTERN.search(line) or QUANTITY_PATTERN.search(context)
        confidence = min(0.98, 0.45 + 0.2 * bool(description_evidence) + 0.18 * bool(ids) + 0.1 * bool(quantity_match))
        for equipment_id in ids or [None]:
            item = {
                "equipment_id": equipment_id,
                "equipment_type": kind,
                "description": line,
                "quantity": int(quantity_match.group(1)) if quantity_match else None,
                "source_line": index + 1,
                "matched_by": "description_and_tag" if equipment_id and description_evidence else "description" if description_evidence else "contextual_tag",
                "confidence_score": round(confidence, 2),
                "confidence_method": "heuristic_evidence",
                "evidence": {"equipment_terms": description_evidence, "tag_candidates": ids, "context": context},
                "related_equipment": [{"equipment_id": candidate, "relationship": "same_context_candidate", "needs_review": True} for candidate in related_candidates],
                "needs_review": confidence < 0.75,
            }
            key = equipment_id or f"{kind}:line:{index + 1}"
            if key in found:
                existing = found[key]
                if line not in existing["evidence"].get("references", []):
                    existing["evidence"].setdefault("references", []).append(line)
                existing["confidence_score"] = max(existing["confidence_score"], item["confidence_score"])
            else:
                found[key] = item
    return list(found.values())


def identify_pumps(text: str) -> list:
    """Compatibility adapter exposing discovered pumps in the legacy shape."""
    results = []
    for item in discover_equipment(text):
        if item["equipment_type"] != "pump":
            continue
        results.append({
            **item,
            "pump_id": item["equipment_id"],
            "matched_by": item["matched_by"],
        })
    return results


def normalize_pump_id(prefix: str, number: str) -> str:
    """Legacy helper retained for callers that normalize split tag parts."""
    return f"{prefix.upper()}-{number.upper()}"
