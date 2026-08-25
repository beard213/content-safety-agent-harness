from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.benchmark import run_benchmark, write_benchmark_report
from src.platform_adapter import MockPlatformAdapter
from src.trace_store import TraceStore


def main() -> None:
    adapter = MockPlatformAdapter("data")
    trace_store = TraceStore("traces")
    result = run_benchmark(adapter, trace_store=trace_store, strategies=["no_rag", "strict_rag", "rag_repair"])
    report = write_benchmark_report(result, Path("reports"), report_name="demo_benchmark_latest")
    summary = {
        "case_count": result["case_count"],
        "best_strategy": result["best_strategy"],
        "score_uplift_vs_no_rag": result["score_uplift_vs_first_strategy"],
        "report": report,
        "strategy_results": [
            {
                "strategy": item["strategy"],
                "average_score": item["average_score"],
                "pass_rate": item["pass_rate"],
                "evidence_coverage_rate": item["evidence_coverage_rate"],
                "label_consistency_rate": item["label_consistency_rate"],
                "average_tool_calls": item["average_tool_calls"],
            }
            for item in result["strategy_results"]
        ],
    }
    Path("reports/demo_benchmark_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
