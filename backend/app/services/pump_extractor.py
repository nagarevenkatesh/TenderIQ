import re

KNOWN_PUMP_ID_PATTERN = re.compile(r"\b(RWP|CWP|BWP|DP|SDP|FFP)[-\s]?(\d{3})\b", re.I)
GENERIC_PUMP_ID_PATTERN = re.compile(r"\b(P|PU|PMP|WP|FP|JCP|SMP)[-\s]?(\d{2,4}[A-Z]?)\b", re.I)
PUMP_RANGE_PATTERN = re.compile(r"\b(RWP|CWP|BWP|DP|SDP|FFP)[-\s]?(\d{3})\s*(?:to|through|[-–—])\s*(?:\1[-\s]?)?(\d{3})\b", re.I)
PUMP_KEYWORDS = ("pump", "pumps", "pumping", "vertical turbine", "horizontal split casing", "filter backwash", "pac dosing", "submersible wash-water recovery", "fire pump", "jockey pump", "pump duty", "pumping system")


def normalize_pump_id(prefix: str, number: str) -> str:
    return f"{prefix.upper()}-{number.upper()}"


def identify_pumps(text: str) -> list:
    lines = (text or "").splitlines()
    results, seen = [], set()
    for idx, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        nearby = " ".join(lines[max(0, idx-1):min(len(lines), idx+2)]).lower()
        has_context = any(word in nearby for word in PUMP_KEYWORDS)
        ranges = list(PUMP_RANGE_PATTERN.finditer(line))
        range_ids = set()
        for match in ranges:
            prefix, start, end = match.group(1).upper(), int(match.group(2)), int(match.group(3))
            if end < start or end-start > 100:
                continue
            for number in range(start, end+1):
                pid = f"{prefix}-{number:03d}"
                range_ids.add(pid)
                if pid not in seen:
                    seen.add(pid); results.append({"pump_id": pid, "description": line, "source_line": idx+1, "matched_by": "pump_id_range"})
        for pattern, needs_context, label in ((KNOWN_PUMP_ID_PATTERN, False, "pump_id"), (GENERIC_PUMP_ID_PATTERN, True, "contextual_pump_tag")):
            if needs_context and not has_context:
                continue
            for match in pattern.finditer(line):
                pid = normalize_pump_id(match.group(1), match.group(2))
                if pid not in range_ids and pid not in seen:
                    seen.add(pid); results.append({"pump_id": pid, "description": line, "source_line": idx+1, "matched_by": label})
        if any(word in line.lower() for word in PUMP_KEYWORDS) and not any(x["source_line"] == idx+1 for x in results):
            results.append({"pump_id": None, "description": line, "source_line": idx+1, "matched_by": "pump_keyword", "needs_review": True})
    return results
