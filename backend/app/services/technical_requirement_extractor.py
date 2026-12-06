import re


NUMBER = r"-?\d+(?:\.\d+)?"

# Patterns support both narrative specifications and common tender-table layouts.
# Each pattern requires a technical label to reduce unrelated numeric matches.
PATTERNS = {
    "rated_head": re.compile(
        rf"\b(?:rated\s+(?:total\s+)?head|total\s+dynamic\s+head|tdh|"
        rf"head\s*\(\s*h\s*\)|manometric\s+head|head|pressure\s+at\s+rated\s+discharge|"
        rf"static\s+head|delivery\s+head|h\s*(?:=|:))\s*"
        rf"(?:\(\s*(mwc|m|metres|meters)\s*\)\s*)?(?:of\s+|is\s+|shall\s+be\s+)?[:：=\-]?\s*"
        rf"({NUMBER})\s*(mwc|m|metres|meters)\b",
        re.I,
    ),
    "operating_head": re.compile(
        rf"\boperating\s+head(?:\s+range)?\s*[:：]?\s*"
        rf"({NUMBER})\s*(?:m|metres|meters)?"
        rf"(?:\s*\([^)]*\))?\s*(?:to|[-–—])\s*"
        rf"({NUMBER})\s*(m|metres|meters)\b",
        re.I,
    ),
    "flow_capacity": re.compile(
        rf"\b(?:rated\s+)?(?:capacity|flow\s*rate|discharge|flow|"
        rf"duty\s*\(\s*q\s*\)|q\s*(?:=|:))"
        rf"(?:\s*\(\s*(m3/hr|m³/hr|m3/h|m³/h|m3/s|m³/s|lps|lpm|lph)\s*\))?(?:\s*\([^)]*\))?\s*(?:of\s+)?[:：=\-]?\s*"
        rf"[:：=\-]?\s*"
        rf"({NUMBER})\s*(?:(?:to|through|[-–—])\s*({NUMBER})\s*)?"
        rf"(m3/hr|m³/hr|m3/h|m³/h|m3/s|m³/s|lps|lpm|lph|"
        rf"litres per second|liters per second|litres per hour|liters per hour)\b",
        re.I,
    ),
    "flow_capacity_table": re.compile(
        rf"\b(?:capacity|flow\s*rate|discharge|flow|duty\s*\(\s*q\s*\)|q)"
        rf"\s*\(\s*(m3/hr|m³/hr|m3/h|m³/h|m3/s|m³/s|lps|lpm|lph)\s*\)"
        rf"\s*[:：=\-]?\s*({NUMBER})"
        rf"(?:\s*(?:to|through|[-–—])\s*({NUMBER}))?",
        re.I,
    ),
    "power": re.compile(
        rf"\b(?:(?:motor|driver|engine)\s+)?"
        rf"(?:power|rating|motor|driver|engine|output)"
        rf"(?:\s+(?:power|rating|output))?"
        rf"(?:\s*\(\s*(kw|hp|bhp)\s*\))?\s*[:：=\-]?\s*"
        rf"(?:(?:not\s+less\s+than|minimum|min\.?|at\s+least)\s*)?"
        rf"({NUMBER})\s*(kw|hp|bhp)\b",
        re.I,
    ),
    "power_minimum": re.compile(
        rf"\b(?:not\s+less\s+than|minimum|min\.?|at\s+least)\s*"
        rf"({NUMBER})\s*(kw|hp|bhp)\b",
        re.I,
    ),
    "power_table": re.compile(
        rf"\b(?:motor(?:\s+rating)?|driver|engine|power)"
        rf"\s*\(\s*(kw|hp|bhp)\s*\)\s*[:：=\-]?\s*({NUMBER})\b",
        re.I,
    ),
    "speed": re.compile(
        rf"\b(?:motor\s+)?(?:speed|rpm|n)"
        rf"(?:\s+not\s+to\s+exceed|\s+maximum|\s+max\.?)?"
        rf"(?:\s*\(\s*rpm\s*\))?\s*(?:shall\s+be|is)?\s*[:：=\-]?\s*({NUMBER})\s*(rpm|r/min)\b",
        re.I,
    ),
    "speed_table": re.compile(
        rf"\b(?:motor\s+)?(?:speed|rpm|n)\s*\(\s*(rpm|r/min)\s*\)"
        rf"\s*[:：=\-]?\s*({NUMBER})\b",
        re.I,
    ),
    "pressure": re.compile(
        rf"\b(?:design\s+)?pressure\s*[:：=\-]?\s*({NUMBER})\s*"
        rf"(kg\s*/?\s*cm2(?:\s*\(g\))?|bar|mpa|kpa|psi)\b",
        re.I,
    ),
    "temperature": re.compile(
        rf"\btemperature\s*[:：=\-]?\s*({NUMBER})\s*(°c|deg\s*c|celsius)\b",
        re.I,
    ),
    "pump_efficiency": re.compile(
        rf"\b(?:(?:minimum|min\.?|overall)\s+)?pump\s+efficiency\s*"
        rf"(?:at\s+(?:the\s+)?rated\s+duty(?:\s+point)?)?\s*"
        rf"[:：=\-]?\s*(?:shall\s+)?(?:not\s+(?:be\s+)?less\s+than\s*)?"
        rf"({NUMBER})\s*%",
        re.I,
    ),
    "motor_efficiency": re.compile(
        rf"\b(?:motor\s+efficiency|efficiency\s+of\s+(?:the\s+)?motor|(?<!pump )efficiency)"
        rf"\s*[:：=\-]?\s*(?:not\s+less\s+than\s*)?({NUMBER})\s*%",
        re.I,
    ),
    "motor_efficiency_class": re.compile(
        r"\b(?:motor\s+efficiency\s+class|efficiency\s+class|efficiency)\s*[:：=\-]?\s*(IE[1-5])\b",
        re.I,
    ),
    "npsha": re.compile(
        rf"\b(?:npsha|npsh\s*a|available\s+npsh|npsh\s+available)\s*"
        rf"[:：=\-]?\s*({NUMBER})\s*(m|metres|meters)\b",
        re.I,
    ),
    "turndown_ratio": re.compile(
        rf"\b(?:turndown|turn\s*down)\s*(?:ratio)?\s*[:：=\-]?\s*"
        rf"({NUMBER})\s*:\s*({NUMBER})\b",
        re.I,
    ),
    "protection_class": re.compile(r"\b(IP\s*\d{2})\b", re.I),
}

PUMP_ID_PATTERN = re.compile(r"\b(?:RWP|CWP|BWP|DP|SDP|FFP)[-\s]?\d{3}\b", re.I)


def get_location_text(location: dict) -> str:
    location = location or {}
    if "page_number" in location:
        return f"Page {location['page_number']}"
    if "sheet_name" in location:
        return f"Sheet: {location['sheet_name']}, Row: {location.get('row_number', 'Unknown')}"
    if "image_line_number" in location:
        return f"Image line {location['image_line_number']}"
    return "Location unavailable"


def get_evidence_text(reference: dict) -> str:
    context = reference.get("context", [])
    if isinstance(context, list) and context:
        return "\n".join(
            item.get("text", "") for item in context
            if isinstance(item, dict) and item.get("text")
        )
    return reference.get("source_text", "") or ""


def _normalise_unit(unit):
    if unit is None:
        return None
    return re.sub(r"\s+", "", str(unit)).lower()


def convert_match_value(requirement_name: str, match: re.Match) -> dict:
    groups = match.groups()

    if requirement_name == "rated_head":
        # Groups: optional unit-before-value, numeric value, unit-after-value.
        unit_before, raw_value, unit_after = groups
        return {"value": float(raw_value), "unit": unit_after or unit_before}

    if requirement_name == "operating_head":
        return {
            "minimum": float(groups[0]),
            "maximum": float(groups[1]),
            "unit": groups[2],
        }

    if requirement_name == "turndown_ratio":
        return {
            "numerator": float(groups[0]),
            "denominator": float(groups[1]),
            "display": f"{groups[0]}:{groups[1]}",
            "unit": None,
        }

    if requirement_name in ("flow_capacity", "flow_capacity_table"):
        if requirement_name == "flow_capacity":
            # Groups: optional unit-before-value, first value, optional second value, unit-after-value.
            unit_before, first, second, unit_after = groups
            unit = unit_after or unit_before
        else:
            # Groups: unit, first value, optional second value.
            unit, first, second = groups
        return {
            "minimum": float(first),
            "maximum": float(second) if second is not None else None,
            "unit": unit,
        }

    if requirement_name in ("power", "power_table", "power_minimum"):
        if requirement_name == "power_minimum":
            raw_value, unit = groups
        elif requirement_name == "power":
            unit_before, raw_value, unit_after = groups
            unit = unit_after or unit_before
        else:
            unit, raw_value = groups
        return {"value": float(raw_value), "unit": unit}

    if requirement_name in ("speed", "speed_table"):
        if requirement_name == "speed":
            raw_value, unit = groups
        else:
            unit, raw_value = groups
        return {"value": float(raw_value), "unit": unit}

    if requirement_name == "protection_class":
        return {"value": groups[0].upper().replace(" ", ""), "unit": None}

    if requirement_name == "motor_efficiency_class":
        return {"value": groups[0].upper(), "unit": None}

    raw_value = groups[0]
    try:
        value = float(raw_value)
    except (TypeError, ValueError):
        value = raw_value

    return {
        "value": value,
        "unit": groups[1] if len(groups) > 1 else None,
    }


def find_requirement_candidates(evidence_text: str) -> dict:
    candidates = {}
    if not evidence_text:
        return candidates

    # Table variants are checked alongside narrative variants. Deduplication
    # below prevents the same evidence from being counted twice.
    for name, pattern in PATTERNS.items():
        matches = []
        for match in pattern.finditer(evidence_text):
            matches.append({
                "value": convert_match_value(name, match),
                "evidence_text": match.group(0).strip(),
            })
        if matches:
            normalized_name = "power" if name == "power_minimum" else name.replace("_table", "")
            candidates.setdefault(normalized_name, []).extend(matches)

    deduplicated = {}
    for name, matches in candidates.items():
        seen = set()
        for item in matches:
            key = (str(item["value"]), item["evidence_text"].lower())
            if key not in seen:
                seen.add(key)
                deduplicated.setdefault(name, []).append(item)
    return deduplicated


def extract_pump_ids(text: str) -> list:
    text = text or ""
    pump_ids = set()
    range_pattern = re.compile(
        r"\b(RWP|CWP|BWP|DP|SDP|FFP)[-\s]?(\d{3})\s*"
        r"(?:to|through|[-–—])\s*"
        r"(?:(RWP|CWP|BWP|DP|SDP|FFP)[-\s]?)?(\d{3})\b",
        re.I,
    )
    for match in range_pattern.finditer(text):
        prefix = match.group(1).upper()
        start, end = int(match.group(2)), int(match.group(4))
        end_prefix = match.group(3)
        if end_prefix and end_prefix.upper() != prefix:
            continue
        if start <= end and end - start <= 100:
            for number in range(start, end + 1):
                pump_ids.add(f"{prefix}-{number:03d}")
    for match in PUMP_ID_PATTERN.finditer(text):
        pump_ids.add(match.group(0).upper().replace(" ", "-"))
    return sorted(pump_ids)


def extract_requirements_from_reference(reference: dict) -> list:
    requirements = []
    evidence_text = get_evidence_text(reference)
    if not evidence_text.strip():
        return requirements

    source_role = reference.get("source_role", "tender_source")
    if source_role == "reference_only":
        return requirements

    if reference.get("context_scope") == "fire_pump_table_unparsed":
        return requirements

    candidates = find_requirement_candidates(evidence_text)
    for name, matches in candidates.items():
        if source_role == "amendment":
            selected = matches[-1]
            requirements.append({
                "requirement": name,
                "value": selected["value"],
                "evidence_text": selected["evidence_text"],
                "source": {
                    "filename": reference.get("filename"),
                    "source_role": source_role,
                    "location": reference.get("location"),
                    "location_description": get_location_text(reference.get("location", {})),
                },
                "is_amended": True,
                "superseded_values": [item["value"] for item in matches[:-1]],
                "review_status": "needs_verification",
                "confidence": "medium",
            })
        else:
            for item in matches:
                requirements.append({
                    "requirement": name,
                    "value": item["value"],
                    "evidence_text": item["evidence_text"],
                    "source": {
                        "filename": reference.get("filename"),
                        "source_role": source_role,
                        "location": reference.get("location"),
                        "location_description": get_location_text(reference.get("location", {})),
                    },
                    "is_amended": False,
                    "superseded_values": [],
                    # Extraction is not equivalent to independent verification.
                    "review_status": "unverified",
                    "confidence": "low",
                })
    return requirements


def apply_amendment_precedence(requirements: list) -> list:
    """
    If a corrigendum provides a value for a requirement, retain the amended
    value as current and move earlier tender values into superseded_values.
    """
    amended_by_name = {}
    for item in requirements:
        if item.get("is_amended"):
            amended_by_name.setdefault(item["requirement"], []).append(item)

    if not amended_by_name:
        return requirements

    result = []
    superseded_by_name = {}
    for item in requirements:
        name = item["requirement"]
        if name in amended_by_name and not item.get("is_amended"):
            superseded_by_name.setdefault(name, []).append(item["value"])
        else:
            result.append(item)

    for name, amended_items in amended_by_name.items():
        latest = amended_items[-1]
        old_values = superseded_by_name.get(name, [])
        latest["superseded_values"] = list(latest.get("superseded_values", [])) + old_values

    return result


def extract_pump_requirements(pump: dict) -> dict:
    all_requirements = []
    for reference in pump.get("source_references", []):
        all_requirements.extend(extract_requirements_from_reference(reference))

    all_requirements = apply_amendment_precedence(all_requirements)

    unique, seen = [], set()
    for requirement in all_requirements:
        key = (
            requirement["requirement"],
            str(requirement["value"]),
            requirement["source"]["filename"],
            str(requirement["source"]["location"]),
            requirement["evidence_text"],
        )
        if key not in seen:
            seen.add(key)
            unique.append(requirement)

    return {
        "pump_id": pump.get("pump_id"),
        "requirements": unique,
        "requirement_count": len(unique),
        "needs_review": any(item["review_status"] != "verified" for item in unique),
    }


def extract_all_pump_requirements(tender_analysis: dict) -> dict:
    results = [
        extract_pump_requirements(pump)
        for pump in tender_analysis.get("pumps", [])
    ]
    return {
        "total_pumps": len(results),
        "total_requirements": sum(item["requirement_count"] for item in results),
        "pumps_needing_review": sum(1 for item in results if item["needs_review"]),
        "pump_requirements": results,
    }
