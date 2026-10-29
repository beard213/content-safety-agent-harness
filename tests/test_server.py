import json
import tempfile
import threading
import time
import urllib.error
import unittest
from pathlib import Path
import urllib.request

from src.server import create_server


class ServerTest(unittest.TestCase):
    def test_cases_and_run_endpoints_return_json(self):
        server = create_server(host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        time.sleep(0.05)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/cases") as response:
                cases = json.loads(response.read().decode("utf-8"))
            self.assertGreaterEqual(len(cases), 12)

            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/run/case_001",
                data=b"{}",
                method="POST",
            )
            with urllib.request.urlopen(request) as response:
                result = json.loads(response.read().decode("utf-8"))
            self.assertEqual(result["report"]["case_id"], "case_001")
        finally:
            server.shutdown()
            server.server_close()

    def test_benchmark_endpoint_writes_latest_report(self):
        server = create_server(host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        time.sleep(0.05)
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/benchmark",
                data=b'{"strategies":["no_rag","strict_rag","rag_repair"]}',
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request) as response:
                benchmark = json.loads(response.read().decode("utf-8"))

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/reports/latest") as response:
                latest = json.loads(response.read().decode("utf-8"))
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/reports/benchmark_latest.html") as response:
                html = response.read().decode("utf-8")

            self.assertIn("report", benchmark)
            self.assertEqual(latest["best_strategy"], "rag_repair")
            self.assertTrue(latest["html_path"].endswith("benchmark_latest.html"))
            self.assertIn("Content Safety AgentEval Benchmark", html)
        finally:
            server.shutdown()
            server.server_close()

    def test_agent_ingest_accepts_collection_payload(self):
        temporary = tempfile.TemporaryDirectory()
        server = create_server(host="127.0.0.1", port=0, trace_dir=Path(temporary.name))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        time.sleep(0.05)
        try:
            payload = {
                "data_source": "youtube",
                "video_id": "yt_live_001",
                "video_title": "虚假投资直播切片",
                "asr_text": "讲师承诺三天翻倍收益，并要求私信转账加入内部群。",
                "comment_list": [{"text": "这像诈骗"}, {"text": "不要转账"}],
                "keyframes": [{"description": "画面显示高收益截图和私信二维码"}],
                "strategy": "rag_repair",
            }
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/agent/ingest",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request) as response:
                result = json.loads(response.read().decode("utf-8"))

            self.assertEqual(result["case"]["case_id"], "youtube_yt_live_001")
            self.assertEqual(result["case"]["source_profile"], "youtube")
            self.assertEqual(result["report"]["risk_type"], "fraud")
            self.assertEqual(result["trace"]["steps"][0]["tool"], "ingest_collection_payload")
            self.assertTrue(result["trace"]["trace_id"])
            self.assertEqual(result["status"], "SUCCESS")
            self.assertFalse(result["idempotent"])
            self.assertEqual(result["trace_id"], result["trace"]["trace_id"])

            retry = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/agent/ingest",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(retry) as response:
                repeated = json.loads(response.read().decode("utf-8"))
            self.assertTrue(repeated["idempotent"])
            self.assertEqual(repeated["trace_id"], result["trace_id"])
        finally:
            server.shutdown()
            server.server_close()
            temporary.cleanup()

    def test_health_and_invalid_ingest_request(self):
        server = create_server(host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        time.sleep(0.05)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as response:
                health = json.loads(response.read().decode("utf-8"))
            self.assertTrue(health["ok"])
            self.assertIn("rag_repair", health["strategies"])

            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/agent/ingest",
                data=b'{"strategy":"unknown"}',
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as context:
                urllib.request.urlopen(request)
            self.assertEqual(context.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
