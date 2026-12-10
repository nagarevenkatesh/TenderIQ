import re
from datetime import datetime
from app.services.pump_extractor import identify_pumps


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
    "voltage": re.compile(
        rf"\b(?:rated\s+|supply\s+)?voltage(?:\s*\(\s*(v|kv)\s*\))?\s*[:：=\-]?\s*({NUMBER}(?:\s*(?:to|[-–—])\s*{NUMBER})?)\s*(v|kv)\b",
        re.I,
    ),
    "frequency": re.compile(
        rf"\b(?:supply\s+)?frequency(?:\s*\(\s*(hz)\s*\))?\s*[:：=\-]?\s*({NUMBER}(?:\s*(?:to|[-–—])\s*{NUMBER})?)\s*(hz)\b",
        re.I,
    ),
    "material_of_construction": re.compile(
        r"\b(?:material\s+of\s+construction|construction\s+material|MOC)\s*[:：=\-]?\s*([^\n;,.]{2,80})",
        re.I,
    ),
    "dimensions": re.compile(
        r"\b(?:overall\s+)?dimensions?\s*[:：=\-]?\s*([0-9.]+\s*(?:x|×|by)\s*[0-9.]+(?:\s*(?:x|×|by)\s*[0-9.]+)?)\s*(mm|cm|m|inch(?:es)?|in)?\b",
        re.I,
    ),
    "capacity": re.compile(
        rf"\b(?:tank|vessel|storage|volume)\s+capacity\s*[:：=\-]?\s*({NUMBER})\s*(litres?|liters?|m3|m³|l|gallons?)\b",
        re.I,
    ),
    "standard": re.compile(
        r"\b(?:IS|ISO|IEC|EN|ASTM|API|AWWA)\s*[- ]?\s*\d{2,6}(?:[-/:][A-Z0-9.]+)*\b",
        re.I,
    ),
    "testing_requirement": re.compile(
        r"\b(?:hydrostatic|hydraulic|performance|routine|acceptance|witness|factory)\s+(?:performance\s+)?tests?(?:\s+(?:shall|must|will)\s+be\s+(?:conducted|performed|required))?[^\n;.]*",
        re.I,
    ),
    "performance_requirement": re.compile(
        r"\b(?:performance\s+(?:requirement|guarantee|criteria)|guaranteed\s+performance)\b[^\n;.]*",
        re.I,
    ),
    "operating_conditions": re.compile(
        r"\boperating\s+(?:conditions?|environment|temperature|pressure)\b[^\n;.]*",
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

    if requirement_name in {"voltage", "frequency"}:
        unit_before, raw_value, unit_after = groups
        return {"value": raw_value.strip(), "unit": unit_after or unit_before}

    if requirement_name == "dimensions":
        return {"value": groups[0].strip(), "unit": groups[1]}

    if requirement_name in {"material_of_construction", "standard", "testing_requirement", "performance_requirement", "operating_conditions"}:
        return {"value": match.group(0).strip(), "unit": None}

    if requirement_name == "capacity":
        return {"value": float(groups[0]), "unit": groups[1]}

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
    return sorted({item["pump_id"] for item in identify_pumps(text) if item.get("pump_id")})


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
    has_location = bool(reference.get("location"))
    complete_context = bool(reference.get("context_complete")) or reference.get("context_scope") in {"complete_page", "data_sheet_section", "complete_image_ocr"}
    ocr_used = bool(reference.get("ocr_used"))
    evidence_score = 0.35 + 0.2 * bool(evidence_text.strip()) + 0.15 * has_location + 0.1 * complete_context - 0.15 * ocr_used
    evidence_score = round(max(0.0, min(1.0, evidence_score)), 2)
    explicit_change = bool(re.search(r"\b(amend(?:ed|ment)?|replace[sd]?|read as|in lieu|revis(?:e|ed|ion)|supersed\w*|delet\w*|omit\w*|insert\w*|cancel\w*|substitut\w*|add(?:ed|ition)?|new requirement)\b", evidence_text, re.I))
    change_type = (
        "unchanged" if re.search(r"\b(remain|remains|otherwise) unchanged\b", evidence_text, re.I)
        else "deleted" if re.search(r"\b(delet\w*|omit\w*|withdraw\w*|cancel\w*)\b", evidence_text, re.I)
        else "added" if re.search(r"\b(add(?:ed|ition)?|new requirement)\b", evidence_text, re.I)
        else "superseded" if re.search(r"\b(supersed\w*|replace[sd]?|in lieu|read as)\b", evidence_text, re.I)
        else "amended" if explicit_change
        else "conflicting" if source_role == "amendment"
        else "original"
    )
    for name, matches in candidates.items():
        if source_role == "amendment":
            selected = matches[-1]
            requirements.append({
                "requirement": name,
                "value": selected["value"],
                "evidence_text": selected["evidence_text"],
                "original_text": selected["evidence_text"],
                "source": {
                    "filename": reference.get("filename"),
                    "source_role": source_role,
                    "location": reference.get("location"),
                    "location_description": get_location_text(reference.get("location", {})),
                },
                "is_amended": explicit_change and change_type not in {"unchanged", "deleted", "conflicting"},
                "change_type": change_type,
                "superseded_values": [item["value"] for item in matches[:-1]],
                "review_status": "needs_verification",
                "validation_status": "unverified",
                "confidence": "medium" if explicit_change else "low",
                "confidence_score": round(max(0.0, evidence_score - (0.1 if not explicit_change else 0.0)), 2),
                "confidence_method": "evidence_presence_score_not_probability",
                "extraction_method": "ocr_rule_based_text_pattern" if ocr_used else "rule_based_text_pattern",
                "needs_review": True,
            })
        else:
            for item in matches:
                requirements.append({
                    "requirement": name,
                    "value": item["value"],
                    "evidence_text": item["evidence_text"],
                    "original_text": item["evidence_text"],
                    "source": {
                        "filename": reference.get("filename"),
                        "source_role": source_role,
                        "location": reference.get("location"),
                        "location_description": get_location_text(reference.get("location", {})),
                    },
                    "is_amended": False,
                    "change_type": "original",
                    "superseded_values": [],
                    # Extraction is not equivalent to independent verification.
                    "review_status": "unverified",
                    "validation_status": "unverified",
                    "confidence": "low",
                    "confidence_score": evidence_score,
                    "confidence_method": "evidence_presence_score_not_probability",
                    "extraction_method": "ocr_rule_based_text_pattern" if ocr_used else "rule_based_text_pattern",
                    "needs_review": True,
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

    for items in amended_by_name.values():
        if len(items) < 2:
            continue
        parsed_dates = {}
        parsed_sequences = {}
        for item in items:
            filename = str(item.get("source", {}).get("filename", ""))
            date_match = re.search(r"(\d{4}[-_]\d{2}[-_]\d{2}|\d{2}[._-]\d{2}[._-]\d{4})", filename)
            sequence_match = re.search(r"\b(?:corrigendum|addendum|amendment)[ _-]*(\d+)\b", filename, re.I)
            if date_match:
                raw = date_match.group(1).replace("_", "-").replace(".", "-")
                for date_format in ("%Y-%m-%d", "%d-%m-%Y"):
                    try:
                        parsed_dates[id(item)] = datetime.strptime(raw, date_format).date()
                        break
                    except ValueError:
                        continue
            if sequence_match:
                parsed_sequences[id(item)] = int(sequence_match.group(1))
        if len(parsed_dates) == len(items) and len(set(parsed_dates.values())) == len(items):
            items.sort(key=lambda item: parsed_dates[id(item)])
        elif len(parsed_sequences) == len(items) and len(set(parsed_sequences.values())) == len(items):
            items.sort(key=lambda item: parsed_sequences[id(item)])
        else:
            for item in items:
                item["is_amended"] = False
                item["change_type"] = "conflicting"
                item["review_status"] = "needs_verification"
                item["needs_review"] = True

    result = []
    superseded_by_name = {}
    for item in requirements:
        name = item["requirement"]
        if name in amended_by_name and any(amended.get("is_amended") for amended in amended_by_name[name]) and not item.get("is_amended"):
            superseded_by_name.setdefault(name, []).append(item["value"])
        else:
            result.append(item)

    for name, amended_items in amended_by_name.items():
        active_items = [item for item in amended_items if item.get("is_amended")]
        if not active_items:
            continue
        latest = active_items[-1]
        old_values = superseded_by_name.get(name, []) + [item["value"] for item in active_items[:-1]]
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
