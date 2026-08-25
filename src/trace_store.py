from __future__ import annotations

import json
from pathlib import Path


class TraceStore:
    def __init__(self, trace_dir: str | Path = "traces") -> None:
        self.trace_dir = Path(trace_dir)
        self.trace_dir.mkdir(parents=True, exist_ok=True)

    def save_trace(self, trace: dict) -> dict:
        trace_id = trace["trace_id"]
        path = self.trace_dir / f"{trace_id}.json"
        with path.open("w", encoding="utf-8") as file:
            json.dump(trace, file, ensure_ascii=False, indent=2)
        return {"trace_id": trace_id, "path": str(path)}

    def load_trace(self, trace_id: str) -> dict:
        safe_id = Path(trace_id).stem
        path = self.trace_dir / f"{safe_id}.json"
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def list_traces(self) -> list[dict]:
        items = []
        for path in sorted(self.trace_dir.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True):
            with path.open("r", encoding="utf-8") as file:
                trace = json.load(file)
            items.append(
                {
                    "trace_id": trace.get("trace_id"),
                    "case_id": trace.get("case_id"),
                    "score": trace.get("evaluation", {}).get("score"),
                    "passed": trace.get("evaluation", {}).get("passed"),
                    "created_at": trace.get("created_at"),
                }
            )
        return items
