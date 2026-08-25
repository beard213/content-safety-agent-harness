from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


class MockPlatformAdapter:
    def __init__(self, data_dir: str | Path = "data") -> None:
        self.data_dir = Path(data_dir)

    def _load_json(self, name: str) -> list[dict]:
        path = self.data_dir / name
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise ValueError(f"{path} must contain a JSON list")
        return data

    def list_cases(self) -> list[dict]:
        return self._load_json("cases.json")

    def get_case(self, case_id: str) -> dict:
        for case in self.list_cases():
            if case.get("case_id") == case_id:
                return case
        raise KeyError(f"case not found: {case_id}")

    def get_rules(self) -> list[dict]:
        return self._load_json("risk_rules.json")

    def get_historical_cases(self) -> list[dict]:
        return self._load_json("historical_cases.json")


class RealPlatformAdapter:
    """Read-only HTTP adapter for an existing content-safety platform."""

    DEFAULT_ENDPOINTS = {
        "cases": "/api/cases",
        "case_detail": "/api/cases/{case_id}",
        "rules": "/api/risk-rules",
        "historical_cases": "/api/historical-cases",
    }

    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        endpoints: dict[str, str] | None = None,
        timeout_seconds: float = 10,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.endpoints = {**self.DEFAULT_ENDPOINTS, **(endpoints or {})}
        self.timeout_seconds = timeout_seconds

    def _get_json(self, endpoint_name: str, **path_params: str) -> object:
        path = self.endpoints[endpoint_name]
        for key, value in path_params.items():
            path = path.replace("{" + key + "}", quote(str(value), safe=""))
        request = Request(f"{self.base_url}{path}", headers=self._headers())
        with urlopen(request, timeout=self.timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def list_cases(self) -> list[dict]:
        data = self._get_json("cases")
        if not isinstance(data, list):
            raise ValueError("cases endpoint must return a JSON list")
        return [self._normalize_case(item, summary=True) for item in data]

    def get_case(self, case_id: str) -> dict:
        data = self._get_json("case_detail", case_id=case_id)
        if not isinstance(data, dict):
            raise ValueError("case detail endpoint must return a JSON object")
        return self._normalize_case(data)

    def get_rules(self) -> list[dict]:
        data = self._get_json("rules")
        if not isinstance(data, list):
            raise ValueError("rules endpoint must return a JSON list")
        return [self._normalize_rule(item) for item in data]

    def get_historical_cases(self) -> list[dict]:
        data = self._get_json("historical_cases")
        if not isinstance(data, list):
            raise ValueError("historical cases endpoint must return a JSON list")
        return [self._normalize_history(item) for item in data]

    def _normalize_case(self, item: dict, summary: bool = False) -> dict:
        normalized = {
            "case_id": str(item.get("case_id") or item.get("id") or item.get("contentId")),
            "platform": str(item.get("platform") or item.get("source") or "unknown"),
            "title": str(item.get("title") or item.get("contentTitle") or ""),
            "human_label": str(item.get("human_label") or item.get("label") or item.get("riskLevel") or "medium_risk"),
            "risk_type": str(item.get("risk_type") or item.get("riskType") or item.get("category") or "unknown"),
        }
        if summary:
            return normalized
        normalized.update(
            {
                "subtitle": str(item.get("subtitle") or item.get("ocrText") or item.get("asrText") or ""),
                "comments": list(item.get("comments") or item.get("commentTexts") or []),
                "keyframe_descriptions": list(item.get("keyframe_descriptions") or item.get("keyframes") or item.get("frames") or []),
                "gold_evidence": list(item.get("gold_evidence") or item.get("goldEvidence") or item.get("evidence") or []),
                "media_url": item.get("media_url") or item.get("mediaUrl") or item.get("minioUrl"),
            }
        )
        return normalized

    def _normalize_rule(self, item: dict) -> dict:
        return {
            "rule_id": str(item.get("rule_id") or item.get("id") or item.get("code")),
            "risk_type": str(item.get("risk_type") or item.get("riskType") or item.get("category") or "unknown"),
            "risk_level": str(item.get("risk_level") or item.get("riskLevel") or "medium_risk"),
            "keywords": list(item.get("keywords") or item.get("terms") or []),
            "description": str(item.get("description") or item.get("desc") or ""),
        }

    def _normalize_history(self, item: dict) -> dict:
        return {
            "case_id": str(item.get("case_id") or item.get("id")),
            "risk_type": str(item.get("risk_type") or item.get("riskType") or item.get("category") or "unknown"),
            "risk_level": str(item.get("risk_level") or item.get("riskLevel") or "medium_risk"),
            "summary": str(item.get("summary") or item.get("title") or ""),
            "evidence": list(item.get("evidence") or item.get("goldEvidence") or []),
        }
