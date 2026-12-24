import tempfile
import unittest
from pathlib import Path

from src.agent import AgentConfig, run_agent, run_agent_on_case
from src.platform_adapter import MockPlatformAdapter
from src.trace_store import TraceStore


class AgentWorkflowTest(unittest.TestCase):
    def test_prediction_is_independent_of_gold_annotations(self):
        adapter = MockPlatformAdapter(data_dir="data")
        case = adapter.get_case("case_004")
        changed = dict(case, risk_type="bogus", human_label="bogus", gold_evidence=["invented"])
        for strategy in ("no_rag", "strict_rag", "rag_repair"):
            cfg = AgentConfig(strategy=strategy)
            first = run_agent_on_case(case, adapter, config=cfg)
            second = run_agent_on_case(changed, adapter, config=cfg)
            self.assertEqual(first["report"], second["report"])

    def test_agent_generates_report_and_trace(self):
        adapter = MockPlatformAdapter(data_dir="data")
        with tempfile.TemporaryDirectory() as temp_dir:
            trace_store = TraceStore(Path(temp_dir))

            result = run_agent("case_001", adapter, trace_store)

            self.assertEqual(result["report"]["case_id"], "case_001")
            self.assertIn("evaluation", result)
            self.assertTrue(result["trace"]["trace_id"])
            self.assertGreaterEqual(len(result["trace"]["steps"]), 5)
            self.assertIn("duration_ms", result["trace"]["steps"][0])
            saved = trace_store.load_trace(result["trace"]["trace_id"])
            self.assertEqual(saved["case_id"], "case_001")

    def test_no_rag_strategy_has_lower_score_than_rag_repair(self):
        adapter = MockPlatformAdapter(data_dir="data")

        no_rag = run_agent("case_004", adapter, config=AgentConfig(strategy="no_rag", repair_enabled=False))
        rag_repair = run_agent("case_004", adapter, config=AgentConfig(strategy="rag_repair", repair_enabled=True))

        self.assertLess(no_rag["evaluation"]["score"], rag_repair["evaluation"]["score"])
        self.assertTrue(any(step["tool"] == "repair_report" for step in rag_repair["trace"]["steps"]))


if __name__ == "__main__":
    unittest.main()
