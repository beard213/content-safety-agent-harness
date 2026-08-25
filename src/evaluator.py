from __future__ import annotations


REQUIRED_REPORT_FIELDS = [
    "case_id",
    "risk_level",
    "risk_type",
    "summary",
    "evidence",
    "similar_cases",
    "recommendation",
    "confidence",
]


def _content_text(case: dict) -> str:
    return "\n".join(
        [
            str(case.get("title", "")),
            str(case.get("subtitle", "")),
            "\n".join(str(item) for item in case.get("comments", [])),
            "\n".join(str(item) for item in case.get("keyframe_descriptions", [])),
        ]
    )


def _schema_completeness(report: dict) -> float:
    present = 0
    for field in REQUIRED_REPORT_FIELDS:
        value = report.get(field)
        if value not in (None, "", []):
            present += 1
    return present / len(REQUIRED_REPORT_FIELDS)


def _evidence_coverage(case: dict, report: dict) -> float:
    gold = case.get("gold_evidence", [])
    evidence = report.get("evidence", [])
    if not gold:
        return 1.0
    hits = 0
    joined = "\n".join(str(item) for item in evidence)
    for expected in gold:
        if str(expected) in joined:
            hits += 1
    return hits / len(gold)


def _evidence_grounded(case: dict, report: dict) -> float:
    evidence = report.get("evidence", [])
    if not evidence:
        return 0.0
    text = _content_text(case)
    grounded = sum(1 for item in evidence if str(item) in text)
    return grounded / len(evidence)


def evaluate_report(case: dict, report: dict) -> dict:
    checks = {
        "schema_completeness": _schema_completeness(report),
        "evidence_coverage": _evidence_coverage(case, report),
        "evidence_grounded": _evidence_grounded(case, report),
        "label_consistency": 1.0 if report.get("risk_level") == case.get("human_label") else 0.0,
        "risk_type_consistency": 1.0 if report.get("risk_type") == case.get("risk_type") else 0.0,
        "similar_case_coverage": 1.0 if report.get("similar_cases") else 0.0,
        "recommendation_completeness": 1.0 if len(str(report.get("recommendation", ""))) >= 8 else 0.0,
    }
    score = sum(checks.values()) / len(checks)
    return {
        "score": round(score, 4),
        "passed": score >= 0.75 and checks["evidence_coverage"] >= 0.5,
        "checks": checks,
    }
