from __future__ import annotations

import uuid
from typing import Any


SOURCE_ALIASES = {
    "youtube": {"youtube", "yt", "video"},
    "tiktok": {"tiktok", "douyin", "aweme"},
    "x": {"x", "twitter", "tweet"},
}


def _first(payload: dict, keys: list[str], default: Any = "") -> Any:
    for key in keys:
        value = payload.get(key)
        if value not in (None, "", []):
            return value
    return default


def _source_profile(payload: dict) -> str:
    value = str(_first(payload, ["data_source", "source", "platform", "site"], "generic")).lower()
    for profile, aliases in SOURCE_ALIASES.items():
        if value in aliases:
            return profile
    return value or "generic"


def _text_from_items(items: Any) -> list[str]:
    if items in (None, ""):
        return []
    if isinstance(items, str):
        return [items]
    if not isinstance(items, list):
        return [str(items)]
    texts: list[str] = []
    for item in items:
        if isinstance(item, str):
            if item:
                texts.append(item)
            continue
        if isinstance(item, dict):
            value = _first(item, ["text", "content", "comment", "description", "caption", "ocr", "asr"], "")
            if value:
                texts.append(str(value))
            continue
        if item is not None:
            texts.append(str(item))
    return texts


def _join_text(*values: Any) -> str:
    texts = []
    for value in values:
        if isinstance(value, list):
            texts.extend(str(item) for item in value if item)
        elif value:
            texts.append(str(value))
    return "\n".join(texts)


def normalize_collection_payload(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("collection payload must be a JSON object")

    profile = _source_profile(payload)
    source_id = str(
        _first(
            payload,
            [
                "case_id",
                "content_id",
                "contentId",
                "video_id",
                "videoId",
                "aweme_id",
                "tweet_id",
                "id",
            ],
            uuid.uuid4().hex[:12],
        )
    )
    title = str(_first(payload, ["title", "video_title", "contentTitle", "desc"], ""))
    subtitle = _join_text(
        _first(payload, ["subtitle", "asr_text", "asrText", "speech_text", "speechText"], ""),
        _first(payload, ["ocr_text", "ocrText"], ""),
        _first(payload, ["full_text", "text"], ""),
        _first(payload, ["description"], ""),
    )
    comments = _text_from_items(_first(payload, ["comments", "comment_list", "commentList", "replies"], []))
    keyframes = _text_from_items(_first(payload, ["keyframes", "keyframe_descriptions", "frames", "media"], []))
    return {
        "case_id": f"{profile}_{source_id}",
        "source_id": source_id,
        "source_profile": profile,
        "platform": profile,
        "title": title,
        "subtitle": subtitle,
        "comments": comments,
        "keyframe_descriptions": keyframes,
        "human_label": str(_first(payload, ["human_label", "label", "riskLevel"], "unknown")),
        "risk_type": str(_first(payload, ["risk_type", "riskType", "category"], "unknown")),
        "gold_evidence": _text_from_items(_first(payload, ["gold_evidence", "goldEvidence", "evidence"], [])),
        "media_url": _first(payload, ["media_url", "mediaUrl", "minio_url", "minioUrl", "video_url", "playUrl", "url"], None),
        "raw_data_source": _first(payload, ["data_source", "source", "platform", "site"], "generic"),
    }
