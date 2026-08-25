import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from src.platform_adapter import MockPlatformAdapter, RealPlatformAdapter


class DemoContentHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        payloads = {
            "/review/cases": b'[{"id":"real_001","platform":"youtube","title":"real case","label":"high_risk","riskType":"fraud"}]',
            "/review/cases/real_001": (
                b'{"id":"real_001","platform":"youtube","title":"real case","subtitle":"three day double return",'
                b'"comments":["do not transfer"],"keyframes":["qr code"],"label":"high_risk","riskType":"fraud",'
                b'"goldEvidence":["three day double return"]}'
            ),
            "/review/rules": b'[{"rule_id":"rule_fraud","risk_type":"fraud","risk_level":"high_risk","keywords":["double return"],"description":"fraud rule"}]',
            "/review/history": b'[{"case_id":"hist_001","risk_type":"fraud","risk_level":"high_risk","summary":"fake investment","evidence":["double return"]}]',
        }
        body = payloads.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


class MockPlatformAdapterTest(unittest.TestCase):
    def test_lists_demo_cases_with_required_fields(self):
        adapter = MockPlatformAdapter(data_dir="data")

        cases = adapter.list_cases()

        self.assertGreaterEqual(len(cases), 30)
        first = cases[0]
        self.assertIn("case_id", first)
        self.assertIn("title", first)
        self.assertIn("human_label", first)

    def test_loads_case_by_id(self):
        adapter = MockPlatformAdapter(data_dir="data")

        case = adapter.get_case("case_001")

        self.assertEqual(case["case_id"], "case_001")
        self.assertIn("gold_evidence", case)
        self.assertGreater(len(case["gold_evidence"]), 0)

    def test_missing_case_raises_key_error(self):
        adapter = MockPlatformAdapter(data_dir="data")

        with self.assertRaises(KeyError):
            adapter.get_case("missing")

    def test_real_platform_adapter_reads_remote_review_api(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), DemoContentHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            adapter = RealPlatformAdapter(
                base_url=f"http://127.0.0.1:{server.server_port}",
                endpoints={
                    "cases": "/review/cases",
                    "case_detail": "/review/cases/{case_id}",
                    "rules": "/review/rules",
                    "historical_cases": "/review/history",
                },
            )

            cases = adapter.list_cases()
            case = adapter.get_case("real_001")

            self.assertEqual(cases[0]["case_id"], "real_001")
            self.assertEqual(case["risk_type"], "fraud")
            self.assertEqual(case["human_label"], "high_risk")
            self.assertEqual(case["keyframe_descriptions"], ["qr code"])
            self.assertEqual(adapter.get_rules()[0]["risk_type"], "fraud")
            self.assertEqual(adapter.get_historical_cases()[0]["case_id"], "hist_001")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
