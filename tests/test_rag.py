import unittest

from src.platform_adapter import MockPlatformAdapter
from src.rag import build_rag_diagnostics, retrieve_rules, retrieve_similar_cases


class RetrievalTest(unittest.TestCase):
    def test_retrieves_relevant_risk_rules(self):
        adapter = MockPlatformAdapter(data_dir="data")
        case = adapter.get_case("case_001")

        rules = retrieve_rules(case, adapter.get_rules(), top_k=2)

        self.assertEqual(len(rules), 2)
        self.assertEqual(rules[0]["risk_type"], "harmful_content")
        self.assertGreater(rules[0]["score"], 0)
        self.assertEqual(rules[0]["retrieval_method"], "hybrid_embedding_bm25_keyword_rrf_rerank")
        self.assertIn("embedding_score", rules[0]["signals"])
        self.assertIn("bm25_score", rules[0]["signals"])
        self.assertIn("keyword_score", rules[0]["signals"])
        self.assertIn("rrf_score", rules[0]["signals"])
        self.assertIn("rerank_score", rules[0]["signals"])

    def test_retrieves_similar_cases_by_text_and_type(self):
        adapter = MockPlatformAdapter(data_dir="data")
        case = adapter.get_case("case_004")

        similar = retrieve_similar_cases(case, adapter.get_historical_cases(), top_k=3)

        self.assertEqual(len(similar), 3)
        self.assertEqual(similar[0]["risk_type"], case["risk_type"])
        self.assertGreater(similar[0]["score"], 0)
        self.assertEqual(similar[0]["retrieval_method"], "hybrid_embedding_bm25_keyword_rrf_rerank")
        self.assertIn("embedding_score", similar[0]["signals"])
        self.assertIn("bm25_score", similar[0]["signals"])
        self.assertIn("rerank_score", similar[0]["signals"])

    def test_builds_rag_diagnostics_for_trace_and_report(self):
        adapter = MockPlatformAdapter(data_dir="data")
        case = adapter.get_case("case_004")

        diagnostics = build_rag_diagnostics(case, adapter.get_rules(), adapter.get_historical_cases(), top_k=3)

        self.assertEqual(diagnostics["retrieval_method"], "hybrid_embedding_bm25_keyword_rrf_rerank")
        self.assertEqual(diagnostics["rule_top_k"], 3)
        self.assertEqual(diagnostics["similar_case_top_k"], 3)
        self.assertGreater(diagnostics["query_token_count"], 0)
        self.assertEqual(diagnostics["top_rule"]["risk_type"], "fraud")
        self.assertEqual(diagnostics["top_similar_case"]["risk_type"], "fraud")
        self.assertIn("embedding_score", diagnostics["top_rule"]["signals"])
        self.assertIn("bm25_score", diagnostics["top_rule"]["signals"])
        self.assertIn("rerank_score", diagnostics["top_rule"]["signals"])


if __name__ == "__main__":
    unittest.main()


class HybridRetrievalComponentTest(unittest.TestCase):
    def test_embedding_recall_handles_semantic_overlap_without_exact_keyword(self):
        case = {
            "case_id": "semantic_case",
            "title": "Space based communication terminal discussion",
            "subtitle": "A video discusses orbital broadband devices and satellite network coverage.",
            "comments": [],
            "keyframe_descriptions": [],
        }
        rules = [
            {
                "rule_id": "satellite_rule",
                "risk_type": "sensitive_technology_discussion",
                "risk_level": "medium_risk",
                "keywords": ["satellite", "terminal"],
                "description": "Sensitive satellite communication terminal and orbital broadband infrastructure discussion.",
            },
            {
                "rule_id": "finance_rule",
                "risk_type": "fraud",
                "risk_level": "high_risk",
                "keywords": ["loan", "cash"],
                "description": "Cash loan promotion and payment fraud.",
            },
        ]

        hits = retrieve_rules(case, rules, top_k=1)

        self.assertEqual(hits[0]["rule_id"], "satellite_rule")
        self.assertGreater(hits[0]["signals"]["embedding_score"], hits[0]["signals"]["bm25_score"] * 0.5)
        self.assertGreater(hits[0]["signals"]["rerank_score"], 0)

    def test_rrf_keeps_rank_contributions_for_multiple_retrievers(self):
        adapter = MockPlatformAdapter(data_dir="data")
        case = adapter.get_case("case_004")

        diagnostics = build_rag_diagnostics(case, adapter.get_rules(), adapter.get_historical_cases(), top_k=3)

        signals = diagnostics["top_rule"]["signals"]
        self.assertIn("embedding_rank", signals)
        self.assertIn("bm25_rank", signals)
        self.assertIn("keyword_rank", signals)
        self.assertIn("rerank_rank", signals)
