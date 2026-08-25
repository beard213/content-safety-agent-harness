from __future__ import annotations

import html
import json
from pathlib import Path
from statistics import mean

from src.agent import AgentConfig, run_agent


def _aggregate_results(strategy: str, results: list[dict]) -> dict:
    if not results:
        return {
            "strategy": strategy,
            "case_count": 0,
            "average_score": 0.0,
            "pass_rate": 0.0,
            "evidence_coverage_rate": 0.0,
            "label_consistency_rate": 0.0,
            "average_tool_calls": 0.0,
            "average_latency_ms": 0.0,
            "repair_activation_rate": 0.0,
            "items": [],
        }
    scores = [item["evaluation"]["score"] for item in results]
    passed = [1 if item["evaluation"]["passed"] else 0 for item in results]
    evidence = [item["evaluation"]["checks"]["evidence_coverage"] for item in results]
    labels = [item["evaluation"]["checks"]["label_consistency"] for item in results]
    tool_calls = [len(item["trace"]["steps"]) for item in results]
    latencies = [item["trace"]["latency_ms"] for item in results]
    repair_runs = [
        1 if any(step["tool"] == "repair_report" for step in item["trace"]["steps"]) else 0
        for item in results
    ]
    return {
        "strategy": strategy,
        "case_count": len(results),
        "average_score": round(mean(scores), 4),
        "pass_rate": round(mean(passed), 4),
        "evidence_coverage_rate": round(mean(evidence), 4),
        "label_consistency_rate": round(mean(labels), 4),
        "average_tool_calls": round(mean(tool_calls), 2),
        "average_latency_ms": round(mean(latencies), 2),
        "repair_activation_rate": round(mean(repair_runs), 4),
        "items": [
            {
                "case_id": item["case"]["case_id"],
                "risk_type": item["report"]["risk_type"],
                "score": item["evaluation"]["score"],
                "passed": item["evaluation"]["passed"],
                "trace_id": item["trace"]["trace_id"],
            }
            for item in results
        ],
    }


def _strategy_config(strategy: str) -> AgentConfig:
    return AgentConfig(strategy=strategy, repair_enabled=strategy == "rag_repair")


def run_benchmark(adapter, trace_store=None, strategies: list[str] | None = None) -> dict:
    strategies = strategies or ["rag_repair"]
    strategy_results = []
    cases = adapter.list_cases()
    for strategy in strategies:
        results = []
        config = _strategy_config(strategy)
        for case in cases:
            results.append(run_agent(case["case_id"], adapter, trace_store, config=config))
        strategy_results.append(_aggregate_results(strategy, results))

    primary = strategy_results[-1]
    best = max(strategy_results, key=lambda item: item["average_score"])
    baseline = strategy_results[0]
    uplift = round(best["average_score"] - baseline["average_score"], 4)
    return {
        **primary,
        "strategy_results": strategy_results,
        "best_strategy": best["strategy"],
        "score_uplift_vs_first_strategy": uplift,
        "experiment": {
            "strategies": strategies,
            "retrieval": "hybrid_rrf",
            "evaluator": "schema+evidence+grounding+label+type+recommendation",
        },
    }


def run_single_strategy_benchmark(adapter, trace_store=None) -> dict:
    results = []
    for case in adapter.list_cases():
        results.append(run_agent(case["case_id"], adapter, trace_store))

    return _aggregate_results("rag_repair", results)


def _percent(value: float) -> str:
    return f"{round(value * 100, 2)}%"


def _benchmark_html(result: dict) -> str:
    rows = "\n".join(
        (
            "<tr>"
            f"<td>{html.escape(item['strategy'])}</td>"
            f"<td>{item['average_score']:.4f}</td>"
            f"<td>{_percent(item['pass_rate'])}</td>"
            f"<td>{_percent(item['evidence_coverage_rate'])}</td>"
            f"<td>{_percent(item['label_consistency_rate'])}</td>"
            f"<td>{item['average_tool_calls']:.2f}</td>"
            f"<td>{item['average_latency_ms']:.2f} ms</td>"
            f"<td>{_percent(item['repair_activation_rate'])}</td>"
            "</tr>"
        )
        for item in result.get("strategy_results", [])
    )
    failed_cases = [
        item
        for strategy in result.get("strategy_results", [])
        for item in strategy.get("items", [])
        if not item.get("passed")
    ][:20]
    failed_rows = "\n".join(
        (
            "<tr>"
            f"<td>{html.escape(item['case_id'])}</td>"
            f"<td>{html.escape(item['risk_type'])}</td>"
            f"<td>{item['score']:.4f}</td>"
            f"<td>{html.escape(item['trace_id'])}</td>"
            "</tr>"
        )
        for item in failed_cases
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Content Safety AgentEval Benchmark</title>
  <style>
    body {{ margin: 32px; font-family: Arial, sans-serif; color: #172033; background: #f6f8fb; }}
    main {{ max-width: 1180px; margin: 0 auto; }}
    h1 {{ margin-bottom: 4px; }}
    .summary {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 20px 0; }}
    .card {{ background: #fff; border: 1px solid #dfe5ed; border-radius: 8px; padding: 14px; }}
    .card strong {{ display: block; font-size: 24px; margin-top: 8px; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #dfe5ed; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid #dfe5ed; text-align: left; font-size: 14px; }}
    th {{ background: #eef4ff; }}
    p {{ color: #5f6b7a; }}
  </style>
</head>
<body>
  <main>
    <h1>Content Safety AgentEval Benchmark</h1>
    <p>Controlled-set report for RAG, repair, trace, and strategy comparison.</p>
    <section class="summary">
      <div class="card"><span>Case Count</span><strong>{result.get('case_count', 0)}</strong></div>
      <div class="card"><span>Best Strategy</span><strong>{html.escape(str(result.get('best_strategy', '')))}</strong></div>
      <div class="card"><span>Average Score</span><strong>{float(result.get('average_score', 0)):.4f}</strong></div>
      <div class="card"><span>Uplift</span><strong>{float(result.get('score_uplift_vs_first_strategy', 0)):.4f}</strong></div>
    </section>
    <h2>Strategy Comparison</h2>
    <table>
      <thead>
        <tr><th>Strategy</th><th>Avg Score</th><th>Pass</th><th>Evidence</th><th>Label</th><th>Tool Calls</th><th>Latency</th><th>Repair</th></tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>
    <h2>First Failed Cases</h2>
    <table>
      <thead><tr><th>Case</th><th>Risk Type</th><th>Score</th><th>Trace</th></tr></thead>
      <tbody>{failed_rows or '<tr><td colspan="4">No failed cases in selected benchmark output.</td></tr>'}</tbody>
    </table>
  </main>
</body>
</html>
"""


def write_benchmark_report(result: dict, reports_dir: str | Path = "reports", report_name: str = "benchmark_latest") -> dict:
    target_dir = Path(reports_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    json_path = target_dir / f"{report_name}.json"
    html_path = target_dir / f"{report_name}.html"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(_benchmark_html(result), encoding="utf-8")
    return {
        "json_path": str(json_path),
        "html_path": str(html_path),
        "best_strategy": result.get("best_strategy"),
        "case_count": result.get("case_count"),
        "average_score": result.get("average_score"),
    }
