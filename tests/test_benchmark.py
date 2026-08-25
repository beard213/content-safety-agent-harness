import json
import tempfile
import unittest
from pathlib import Path

from src.benchmark import run_benchmark, write_benchmark_report
from src.platform_adapter import MockPlatformAdapter


class BenchmarkTest(unittest.TestCase):
    def test_benchmark_aggregates_agent_eval_metrics(self):
        adapter = MockPlatformAdapter(data_dir="data")

        result = run_benchmark(adapter)

        self.assertGreaterEqual(result["case_count"], 30)
        self.assertIn("average_score", result)
        self.assertIn("pass_rate", result)
        self.assertIn("average_tool_calls", result)
        self.assertGreater(result["average_tool_calls"], 0)

    def test_benchmark_compares_agent_strategies(self):
        adapter = MockPlatformAdapter(data_dir="data")

        result = run_benchmark(adapter, strategies=["no_rag", "strict_rag", "rag_repair"])

        self.assertEqual([item["strategy"] for item in result["strategy_results"]], ["no_rag", "strict_rag", "rag_repair"])
        self.assertLess(
            result["strategy_results"][0]["average_score"],
            result["strategy_results"][2]["average_score"],
        )

    def test_writes_json_and_html_benchmark_report(self):
        adapter = MockPlatformAdapter(data_dir="data")
        result = run_benchmark(adapter, strategies=["no_rag", "strict_rag", "rag_repair"])

        with tempfile.TemporaryDirectory() as tmp:
            report = write_benchmark_report(result, Path(tmp), report_name="agent_eval_report")

            self.assertTrue(Path(report["json_path"]).exists())
            self.assertTrue(Path(report["html_path"]).exists())
            parsed = json.loads(Path(report["json_path"]).read_text(encoding="utf-8"))
            html = Path(report["html_path"]).read_text(encoding="utf-8")
            self.assertEqual(parsed["best_strategy"], "rag_repair")
            self.assertIn("Content Safety AgentEval Benchmark", html)
            self.assertIn("rag_repair", html)


if __name__ == "__main__":
    unittest.main()
