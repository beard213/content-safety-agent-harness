from __future__ import annotations

import argparse
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import time

from src.agent import AgentConfig, run_agent, run_agent_on_case
from src.benchmark import run_benchmark, write_benchmark_report
from src.ingest import normalize_collection_payload
from src.platform_adapter import MockPlatformAdapter
from src.trace_store import TraceStore


ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "src" / "web"
REPORTS_DIR = ROOT / "reports"
SUPPORTED_STRATEGIES = {"no_rag", "strict_rag", "rag_repair"}


def _json_bytes(payload: object) -> bytes:
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def _content_type(path: Path) -> str:
    if path.suffix == ".html":
        return "text/html; charset=utf-8"
    if path.suffix == ".json":
        return "application/json; charset=utf-8"
    return "application/octet-stream"


def create_handler(adapter: MockPlatformAdapter, trace_store: TraceStore):
    latest_report: dict = {}

    class AgentEvalHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(WEB_DIR), **kwargs)

        def _send_json(self, payload: object, status: int = 200) -> None:
            body = _json_bytes(payload)
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def _send_error_json(self, message: str, status: int = 400) -> None:
            self._send_json({"error": message}, status=status)

        def _strategy_from_payload(self, payload: dict) -> str:
            strategy = str(payload.get("strategy", "rag_repair")).strip().lower()
            if strategy not in SUPPORTED_STRATEGIES:
                raise ValueError(f"unsupported strategy: {strategy}")
            return strategy

        def _ingest_response(self, case: dict, trace: dict, *, idempotent: bool) -> dict:
            return {
                "status": "SUCCESS",
                "idempotent": idempotent,
                "case_id": case["case_id"],
                "trace_id": trace["trace_id"],
                "case": case,
                "report": trace["report"],
                "evaluation": trace["evaluation"],
                "trace": trace,
            }

        def _send_report_file(self, filename: str) -> None:
            report_path = (REPORTS_DIR / filename).resolve()
            if REPORTS_DIR.resolve() not in report_path.parents:
                self._send_error_json("invalid report path", status=400)
                return
            if not report_path.exists() or not report_path.is_file():
                self._send_error_json("report not found", status=404)
                return
            body = report_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", _content_type(report_path))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                if path == "/api/cases":
                    cases = [
                        {
                            "case_id": item["case_id"],
                            "platform": item["platform"],
                            "title": item["title"],
                            "human_label": item["human_label"],
                            "risk_type": item["risk_type"],
                        }
                        for item in adapter.list_cases()
                    ]
                    self._send_json(cases)
                    return
                if path == "/health":
                    self._send_json(
                        {
                            "ok": True,
                            "service": "content-safety-agenteval-harness",
                            "strategies": sorted(SUPPORTED_STRATEGIES),
                            "trace_dir": str(trace_store.trace_dir),
                        }
                    )
                    return
                if path.startswith("/api/cases/"):
                    case_id = unquote(path.rsplit("/", 1)[-1])
                    self._send_json(adapter.get_case(case_id))
                    return
                if path == "/api/traces":
                    self._send_json(trace_store.list_traces())
                    return
                if path.startswith("/reports/"):
                    self._send_report_file(unquote(path.rsplit("/", 1)[-1]))
                    return
                if path == "/api/reports/latest":
                    if not latest_report:
                        self._send_json({"error": "no benchmark report generated yet"}, status=404)
                        return
                    self._send_json(latest_report)
                    return
                if path.startswith("/api/traces/"):
                    trace_id = unquote(path.rsplit("/", 1)[-1])
                    self._send_json(trace_store.load_trace(trace_id))
                    return
            except KeyError as exc:
                self._send_error_json(str(exc), status=404)
                return
            except FileNotFoundError as exc:
                self._send_error_json(str(exc), status=404)
                return
            return super().do_GET()

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                length = int(self.headers.get("Content-Length", "0") or "0")
                payload: dict = {}
                if length:
                    raw_body = self.rfile.read(length)
                    if raw_body.strip():
                        payload = json.loads(raw_body)
                if not isinstance(payload, dict):
                    raise ValueError("request body must be a JSON object")
                if path.startswith("/api/run/"):
                    case_id = unquote(path.rsplit("/", 1)[-1])
                    strategy = self._strategy_from_payload(payload)
                    self._send_json(run_agent(case_id, adapter, trace_store, config=AgentConfig(strategy=strategy, repair_enabled=strategy == "rag_repair")))
                    return
                if path == "/api/agent/ingest":
                    step_started = time.perf_counter()
                    strategy = self._strategy_from_payload(payload)
                    case = normalize_collection_payload(payload)
                    case["ingest_key"] = f"{case['ingest_key']}:{strategy}"
                    existing = trace_store.find_by_ingest_key(case["ingest_key"])
                    if existing:
                        self._send_json(self._ingest_response(case, existing, idempotent=True))
                        return
                    pre_steps = [
                        {
                            "tool": "ingest_collection_payload",
                            "status": "success",
                            "duration_ms": round((time.perf_counter() - step_started) * 1000, 2),
                            "source_profile": case["source_profile"],
                            "source_id": case["source_id"],
                        }
                    ]
                    result = run_agent_on_case(
                        case,
                        adapter,
                        trace_store,
                        config=AgentConfig(strategy=strategy, repair_enabled=strategy == "rag_repair"),
                        pre_steps=pre_steps,
                    )
                    self._send_json(self._ingest_response(case, result["trace"], idempotent=False))
                    return
                if path.startswith("/api/replay/"):
                    trace_id = unquote(path.rsplit("/", 1)[-1])
                    trace = trace_store.load_trace(trace_id)
                    self._send_json(run_agent(trace["case_id"], adapter, trace_store))
                    return
                if path == "/api/benchmark":
                    nonlocal latest_report
                    strategies = payload.get("strategies") or ["no_rag", "strict_rag", "rag_repair"]
                    result = run_benchmark(adapter, trace_store, strategies=strategies)
                    latest_report = write_benchmark_report(result, REPORTS_DIR, report_name="benchmark_latest")
                    result["report"] = latest_report
                    self._send_json(result)
                    return
            except KeyError as exc:
                self._send_error_json(str(exc), status=404)
                return
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_error_json(str(exc), status=400)
                return
            self._send_error_json(f"unknown endpoint: {path}", status=404)

    return AgentEvalHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8088,
    *,
    data_dir: str | Path | None = None,
    trace_dir: str | Path | None = None,
) -> ThreadingHTTPServer:
    adapter = MockPlatformAdapter(data_dir or ROOT / "data")
    trace_store = TraceStore(trace_dir or ROOT / "traces")
    return ThreadingHTTPServer((host, port), create_handler(adapter, trace_store))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Content Safety AgentEval Harness server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()
    server = create_server(args.host, args.port)
    print(f"Content Safety AgentEval Harness listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
