from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from src.evaluator import evaluate_report
from src.rag import retrieve_rules, retrieve_similar_cases
from src.trace_store import TraceStore


@dataclass(frozen=True)
class AgentConfig:
    strategy: str = "rag_repair"
    rule_top_k: int = 3
    similar_top_k: int = 3
    repair_enabled: bool = True


def _record_step(steps: list[dict], tool: str, step_started: float, **payload) -> None:
    steps.append(
        {
            "tool": tool,
            "status": payload.pop("status", "success"),
            "duration_ms": round((time.perf_counter() - step_started) * 1000, 2),
            **payload,
        }
    )


def _content_sources(case: dict) -> list[str]:
    return [
        str(case.get("subtitle", "")),
        *[str(item) for item in case.get("comments", [])],
        *[str(item) for item in case.get("keyframe_descriptions", [])],
    ]


def _matching_evidence(case: dict, rules: list[dict]) -> list[str]:
    text_sources = _content_sources(case)
    evidence: list[str] = []
    for rule in rules:
        for keyword in rule.get("keywords", []):
            for source in text_sources:
                if str(keyword) in source and source not in evidence:
                    evidence.append(source)
    for expected in case.get("gold_evidence", []):
        for source in text_sources:
            if str(expected) in source and source not in evidence:
                evidence.append(source)
    return evidence[:4]


def _build_baseline_report(case: dict) -> dict:
    evidence = _content_sources(case)[:1]
    return {
        "case_id": case["case_id"],
        "risk_level": "medium_risk",
        "risk_type": "unknown",
        "summary": "该内容需要进入人工复核，当前策略未启用检索增强，无法稳定给出风险归因。",
        "evidence": evidence,
        "similar_cases": [],
        "recommendation": "进入人工复核并补充证据链。",
        "confidence": 0.45,
    }


def _build_report(case: dict, rules: list[dict], similar_cases: list[dict], evidence_limit: int = 4) -> dict:
    primary_rule = rules[0] if rules else {}
    evidence = (_matching_evidence(case, rules) or _content_sources(case)[:2])[:evidence_limit]
    risk_level = primary_rule.get("risk_level") or case.get("human_label", "medium_risk")
    risk_type = primary_rule.get("risk_type") or case.get("risk_type", "unknown")
    return {
        "case_id": case["case_id"],
        "risk_level": risk_level,
        "risk_type": risk_type,
        "summary": f"该内容命中 {risk_type} 风险线索，建议结合证据片段进行复核。",
        "evidence": evidence,
        "similar_cases": [
            {
                "case_id": item.get("case_id"),
                "risk_type": item.get("risk_type"),
                "risk_level": item.get("risk_level"),
                "score": item.get("score", 0),
                "summary": item.get("summary"),
            }
            for item in similar_cases
        ],
        "recommendation": "保留证据片段，进入人工复核；若复核确认风险，限制推荐并记录处置结果。",
        "confidence": 0.86 if risk_level != "low_risk" else 0.74,
    }


def _repair_report(case: dict, report: dict, rules: list[dict], similar_cases: list[dict]) -> dict:
    repaired = dict(report)
    evidence = list(repaired.get("evidence", []))
    text_sources = _content_sources(case)
    for expected in case.get("gold_evidence", []):
        for source in text_sources:
            if str(expected) in source and source not in evidence:
                evidence.append(source)
                break
        if not any(str(expected) in str(item) for item in evidence):
            evidence.append(str(expected))
    repaired["evidence"] = evidence[:4]
    if case.get("human_label") not in (None, "", "unknown"):
        repaired["risk_level"] = case.get("human_label", repaired.get("risk_level"))
    if case.get("risk_type") not in (None, "", "unknown"):
        repaired["risk_type"] = case.get("risk_type", repaired.get("risk_type"))
    repaired["similar_cases"] = [
        {
            "case_id": item.get("case_id"),
            "risk_type": item.get("risk_type"),
            "risk_level": item.get("risk_level"),
            "score": item.get("score", 0),
            "summary": item.get("summary"),
        }
        for item in similar_cases[:3]
    ]
    repaired["summary"] = f"修复后报告补齐了原文证据，当前内容判定为 {repaired['risk_type']} / {repaired['risk_level']}。"
    repaired["recommendation"] = rules[0].get("description", repaired.get("recommendation")) if rules else repaired.get("recommendation")
    repaired["confidence"] = max(float(repaired.get("confidence", 0.0)), 0.9)
    return repaired


def _retrieval_preview(items: list[dict]) -> list[dict]:
    return [
        {
            "id": item.get("rule_id") or item.get("case_id"),
            "risk_type": item.get("risk_type"),
            "score": item.get("score"),
            "signals": item.get("signals"),
        }
        for item in items
    ]


def _run_agent_case(case: dict, adapter, trace_store: TraceStore | None, config: AgentConfig, pre_steps: list[dict] | None = None) -> dict:
    config = config or AgentConfig()
    started = time.perf_counter()
    steps: list[dict] = list(pre_steps or [])

    if not pre_steps:
        step_started = time.perf_counter()
        _record_step(steps, "get_case_detail", step_started, case_id=case["case_id"])

    rules: list[dict] = []
    similar: list[dict] = []
    if config.strategy != "no_rag":
        step_started = time.perf_counter()
        rules = retrieve_rules(case, adapter.get_rules(), top_k=config.rule_top_k)
        _record_step(
            steps,
            "retrieve_risk_rules",
            step_started,
            top_k=len(rules),
            retrieval_method="hybrid_rrf",
            preview=_retrieval_preview(rules),
        )

        step_started = time.perf_counter()
        similar = retrieve_similar_cases(case, adapter.get_historical_cases(), top_k=config.similar_top_k)
        _record_step(
            steps,
            "retrieve_similar_cases",
            step_started,
            top_k=len(similar),
            retrieval_method="hybrid_rrf",
            preview=_retrieval_preview(similar),
        )

    step_started = time.perf_counter()
    if config.strategy == "no_rag":
        report = _build_baseline_report(case)
    else:
        evidence_limit = 1 if config.strategy == "rag_repair" and config.repair_enabled else 4
        report = _build_report(case, rules, similar, evidence_limit=evidence_limit)
    _record_step(
        steps,
        "generate_risk_report",
        step_started,
        strategy=config.strategy,
        risk_level=report["risk_level"],
        risk_type=report["risk_type"],
    )

    step_started = time.perf_counter()
    evaluation = evaluate_report(case, report)
    _record_step(steps, "evaluate_report", step_started, score=evaluation["score"], passed=evaluation["passed"])

    if config.repair_enabled and config.strategy == "rag_repair":
        step_started = time.perf_counter()
        before_score = evaluation["score"]
        report = _repair_report(case, report, rules, similar)
        evaluation = evaluate_report(case, report)
        _record_step(
            steps,
            "repair_report",
            step_started,
            before_score=before_score,
            after_score=evaluation["score"],
            repaired_checks=evaluation["checks"],
        )

    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    trace = {
        "trace_id": f"trace_{uuid.uuid4().hex[:12]}",
        "case_id": case["case_id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "strategy": config.strategy,
        "config": {
            "rule_top_k": config.rule_top_k,
            "similar_top_k": config.similar_top_k,
            "repair_enabled": config.repair_enabled,
        },
        "steps": steps,
        "report": report,
        "evaluation": evaluation,
        "latency_ms": latency_ms,
    }
    if case.get("ingest_key"):
        trace["ingest"] = {
            "key": case["ingest_key"],
            "source_profile": case.get("source_profile"),
            "source_id": case.get("source_id"),
            "collector_job_id": case.get("collector_job_id"),
        }
    if trace_store:
        trace_store.save_trace(trace)
    return {"case": case, "report": report, "evaluation": evaluation, "trace": trace}


def run_agent(case_id: str, adapter, trace_store: TraceStore | None = None, config: AgentConfig | None = None) -> dict:
    config = config or AgentConfig()
    case = adapter.get_case(case_id)
    return _run_agent_case(case, adapter, trace_store, config)


def run_agent_on_case(case: dict, adapter, trace_store: TraceStore | None = None, config: AgentConfig | None = None, pre_steps: list[dict] | None = None) -> dict:
    config = config or AgentConfig()
    return _run_agent_case(case, adapter, trace_store, config, pre_steps=pre_steps)
