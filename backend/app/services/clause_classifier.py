"""Separate obligation detection from consequence-based criticality."""
import re
import json
import os


CRITICALITY_RULES = {
    "critical": (
        re.compile(r"\b(eligibility|qualification criteria|disqualif\w*|rejected|non[- ]responsive|emd|earnest money|bid security|submission deadline|last date|closing date|statutory|essential (?:statutory|contractual|contract)\s+(?:requirement|condition|obligation))\b", re.I),
    ),
    "high": (
        re.compile(r"\b(technical compliance|performance guarantee|performance test|acceptance test|inspection|safety requirement|rated duty|guaranteed performance)\b", re.I),
    ),
    "medium": (
        re.compile(r"\b(delivery|warranty|payment|invoice|documentation|documents? to submit|liquidated damages|penalt\w*|contract condition)\b", re.I),
    ),
}


def classify_clause(text: str, category: str = "", rules: dict | None = None) -> dict:
    clause = (text or "").strip()
    combined = f"{category} {clause}"
    if not clause:
        return {"obligation": "unclear", "criticality": "low", "reason": "No clause text was available.", "confidence": "low", "confidence_score": 0.0, "needs_review": True}

    if re.search(r"\b(must not|shall not|is prohibited|are prohibited|may not)\b", clause, re.I):
        obligation = "prohibited"
    elif re.search(r"\b(not required|need not|optional|may choose|at its option)\b", clause, re.I):
        obligation = "optional"
    elif re.search(r"\b(if|unless|where applicable|subject to|in the event|provided that)\b", clause, re.I):
        obligation = "conditional"
    elif re.search(r"\b(shall|must|required to|is required|are required|mandatory)\b", clause, re.I):
        obligation = "mandatory"
    elif re.search(r"\b(may|can|recommended)\b", clause, re.I):
        obligation = "optional"
    elif re.search(r"\b(is|are|means|includes|refers to|information|background)\b", clause, re.I):
        obligation = "informational"
    else:
        obligation = "unclear"

    configured_rules = rules
    if configured_rules is None:
        raw_rules = os.getenv("TENDERIQ_CRITICALITY_RULES")
        if raw_rules:
            try:
                configured_rules = {
                    level: tuple(re.compile(pattern, re.I) for pattern in patterns)
                    for level, patterns in json.loads(raw_rules).items()
                    if level in {"critical", "high", "medium"}
                }
            except (json.JSONDecodeError, TypeError, re.error) as exc:
                raise ValueError(f"Invalid TENDERIQ_CRITICALITY_RULES JSON: {exc}") from exc
        else:
            configured_rules = CRITICALITY_RULES
    criticality = "low"
    reason = "The clause provides general or informational conditions without a clear high-impact consequence."
    for level in ("critical", "high", "medium"):
        patterns = configured_rules.get(level, ())
        if any(pattern.search(combined) for pattern in patterns):
            criticality = level
            if level == "critical":
                reason = "The clause concerns eligibility, rejection, bid security, a binding deadline, or a statutory condition."
            elif level == "high":
                reason = "The clause affects essential technical compliance, performance, testing, inspection, or safety."
            else:
                reason = "The clause sets a material delivery, warranty, payment, documentation, or contractual obligation."
            break

    conditional = obligation == "conditional"
    if conditional and criticality == "critical":
        reason += " Its application depends on the stated condition."
    score = 0.86 if obligation in {"mandatory", "prohibited"} else 0.72 if obligation in {"optional", "informational", "conditional"} else 0.48
    if obligation == "unclear":
        score = min(score, 0.45)
    return {
        "obligation": obligation,
        "criticality": criticality,
        "reason": reason,
        "confidence": "high" if score >= 0.8 else "medium" if score >= 0.6 else "low",
        "confidence_score": score,
        "needs_review": score < 0.6 or obligation == "unclear",
    }
