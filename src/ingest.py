from __future__ import annotations

import hashlib
import json
from typing import Any


SOURCE_ALIASES = {
    "youtube": {"youtube", "yt", "video"},
    "tiktok": {"tiktok", "douyin", "aweme"},
    "x": {"x", "twitter", "tweet"},
    "facebook": {"facebook", "fb"},
    "instagram": {"instagram", "ig", "insta"},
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


def _stable_fallback_source_id(payload: dict, profile: str) -> str:
    """Make retries stable even when an upstream payload lacks a video ID.

    A random UUID makes the same collector retry look like a new case on every
    request.  A content fingerprint is not a substitute for a platform video
    ID, but it is a safe fallback until the collector supplies one.
    """
    fingerprint_fields = {
        "profile": profile,
        "content_url": _first(payload, ["content_url", "contentUrl", "source_url", "sourceUrl", "url"], ""),
        "title": _first(payload, ["title", "video_title", "contentTitle", "desc"], ""),
        "text": _first(payload, ["subtitle", "asr_text", "asrText", "full_text", "text", "description"], ""),
        "author": _first(payload, ["author_id", "authorId", "author_name", "authorName"], ""),
    }
    canonical = json.dumps(fingerprint_fields, ensure_ascii=False, sort_keys=True, default=str)
    return f"derived_{hashlib.sha256(canonical.encode('utf-8')).hexdigest()[:20]}"


def _source_id(payload: dict, profile: str) -> str:
    value = _first(
        payload,
        [
            "case_id",
            "content_id",
            "contentId",
            "video_id",
            "videoId",
            "source_video_id",
            "sourceVideoId",
            "aweme_id",
            "tweet_id",
            "id",
        ],
        "",
    )
    return str(value).strip() or _stable_fallback_source_id(payload, profile)


def normalize_collection_payload(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("collection payload must be a JSON object")

    profile = _source_profile(payload)
    source_id = _source_id(payload, profile)
    title = str(_first(payload, ["title", "video_title", "contentTitle", "desc"], ""))
    subtitle = _join_text(
        _first(payload, ["subtitle", "asr_text", "asrText", "speech_text", "speechText"], ""),
        _first(payload, ["ocr_text", "ocrText"], ""),
        _first(payload, ["full_text", "text"], ""),
        _first(payload, ["description"], ""),
    )
    comments = _text_from_items(_first(payload, ["comments", "comment_list", "commentList", "replies"], []))
    keyframes = _text_from_items(_first(payload, ["keyframes", "keyframe_descriptions", "frames", "media"], []))
    content_url = _first(payload, ["content_url", "contentUrl", "source_url", "sourceUrl", "url"], "")
    media_url = _first(payload, ["media_url", "mediaUrl", "minio_url", "minioUrl", "video_url", "playUrl"], None)
    if not any([title, subtitle, comments, keyframes, content_url, media_url]):
        raise ValueError("collection payload must contain content text, media URL, or source URL")

    explicit_key = str(_first(payload, ["idempotency_key", "idempotencyKey"], "")).strip()
    ingest_key = explicit_key or f"{profile}:{source_id}"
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
        "media_url": media_url,
        "content_url": content_url,
        "thumbnail_url": _first(payload, ["thumbnail_url", "thumbnailUrl", "cover_url", "coverUrl"], None),
        "author_id": str(_first(payload, ["author_id", "authorId"], "")),
        "author_name": str(_first(payload, ["author_name", "authorName", "author", "username"], "")),
        "author_url": _first(payload, ["author_url", "authorUrl", "homepage_url", "homepageUrl"], None),
        "published_at": _first(payload, ["published_at", "publishedAt", "created_at", "createdAt"], None),
        "collector_job_id": str(_first(payload, ["collector_job_id", "collectorJobId", "job_id", "jobId"], "")),
        "ingest_key": ingest_key,
        "raw_data_source": _first(payload, ["data_source", "source", "platform", "site"], "generic"),
    }
