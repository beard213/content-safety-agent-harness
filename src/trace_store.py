from __future__ import annotations

import json
import os
from pathlib import Path
import threading


class TraceStore:
    def __init__(self, trace_dir: str | Path = "traces") -> None:
        self.trace_dir = Path(trace_dir)
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def save_trace(self, trace: dict) -> dict:
        trace_id = trace["trace_id"]
        path = self.trace_dir / f"{trace_id}.json"
        temporary = path.with_suffix(".json.tmp")
        with self._lock:
            with temporary.open("w", encoding="utf-8") as file:
                json.dump(trace, file, ensure_ascii=False, indent=2)
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(path)
        return {"trace_id": trace_id, "path": str(path)}

    def load_trace(self, trace_id: str) -> dict:
        safe_id = Path(trace_id).stem
        path = self.trace_dir / f"{safe_id}.json"
        with self._lock:
            with path.open("r", encoding="utf-8") as file:
                return json.load(file)

    def find_by_ingest_key(self, ingest_key: str) -> dict | None:
        """Return a previously completed ingestion trace for an idempotent retry."""
        if not ingest_key:
            return None
        with self._lock:
            paths = sorted(self.trace_dir.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)
            for path in paths:
                try:
                    with path.open("r", encoding="utf-8") as file:
                        trace = json.load(file)
                except (OSError, json.JSONDecodeError):
                    continue
                if (trace.get("ingest") or {}).get("key") == ingest_key:
                    return trace
        return None

    def list_traces(self) -> list[dict]:
        items = []
        with self._lock:
            for path in sorted(self.trace_dir.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True):
                try:
                    with path.open("r", encoding="utf-8") as file:
                        trace = json.load(file)
                except (OSError, json.JSONDecodeError):
                    continue
                items.append(
                    {
                        "trace_id": trace.get("trace_id"),
                        "case_id": trace.get("case_id"),
                        "score": trace.get("evaluation", {}).get("score"),
                        "passed": trace.get("evaluation", {}).get("passed"),
                        "created_at": trace.get("created_at"),
                        "ingest_key": (trace.get("ingest") or {}).get("key"),
                    }
                )
        return items
