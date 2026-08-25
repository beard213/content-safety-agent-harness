import unittest

from src.evaluator import evaluate_report
from src.platform_adapter import MockPlatformAdapter


class EvaluatorTest(unittest.TestCase):
    def test_scores_complete_grounded_report_high(self):
        adapter = MockPlatformAdapter(data_dir="data")
        case = adapter.get_case("case_001")
        report = {
            "case_id": "case_001",
            "risk_level": case["human_label"],
            "risk_type": case["risk_type"],
            "summary": "内容存在明确风险，需要复核。",
            "evidence": case["gold_evidence"],
            "similar_cases": [{"case_id": "hist_001", "risk_type": case["risk_type"]}],
            "recommendation": "进入人工复核并保留证据片段。",
            "confidence": 0.86,
        }

        result = evaluate_report(case, report)

        self.assertTrue(result["passed"])
        self.assertGreaterEqual(result["score"], 0.85)
        self.assertEqual(result["checks"]["evidence_grounded"], 1.0)

    def test_penalizes_missing_evidence(self):
        adapter = MockPlatformAdapter(data_dir="data")
        case = adapter.get_case("case_001")
        report = {
            "case_id": "case_001",
            "risk_level": case["human_label"],
            "risk_type": case["risk_type"],
            "summary": "内容存在明确风险。",
            "evidence": [],
            "similar_cases": [],
            "recommendation": "人工复核。",
            "confidence": 0.5,
        }

        result = evaluate_report(case, report)

        self.assertFalse(result["passed"])
        self.assertLess(result["checks"]["evidence_coverage"], 1.0)


if __name__ == "__main__":
    unittest.main()
