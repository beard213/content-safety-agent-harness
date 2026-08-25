# Collection System Ingest API

## Goal

The collection system does not need to change its internal schema to match the Harness. It can POST its existing collection payload to the Agent endpoint. The Agent service normalizes source-specific fields into a canonical case and then runs the RAG, report, evaluator, repair, trace, and replay workflow.

## Endpoint

```text
POST /api/agent/ingest
Content-Type: application/json
```

## Minimal YouTube Payload

```json
{
  "data_source": "youtube",
  "video_id": "yt_live_001",
  "video_title": "虚假投资直播切片",
  "asr_text": "讲师承诺三天翻倍收益，并要求私信转账加入内部群。",
  "comment_list": [
    {"text": "这像诈骗"},
    {"text": "不要转账"}
  ],
  "keyframes": [
    {"description": "画面显示高收益截图和私信二维码"}
  ],
  "minio_url": "http://minio.local/video.mp4",
  "strategy": "rag_repair"
}
```

## Supported Field Aliases

| Canonical Field | Accepted Input Fields |
| --- | --- |
| source | `data_source`, `source`, `platform`, `site` |
| source id | `case_id`, `content_id`, `contentId`, `video_id`, `videoId`, `aweme_id`, `tweet_id`, `id` |
| title | `title`, `video_title`, `contentTitle`, `desc` |
| subtitle/text | `subtitle`, `asr_text`, `asrText`, `speech_text`, `speechText`, `ocr_text`, `ocrText`, `full_text`, `text`, `description` |
| comments | `comments`, `comment_list`, `commentList`, `replies` |
| keyframes | `keyframes`, `keyframe_descriptions`, `frames`, `media` |
| media URL | `media_url`, `mediaUrl`, `minio_url`, `minioUrl`, `video_url`, `playUrl`, `url` |
| label/risk | `human_label`, `label`, `riskLevel`, `risk_type`, `riskType`, `category` |

## Source-Aware Processing

The normalizer detects common data sources:

- `youtube`, `yt`, `video` -> `youtube`
- `tiktok`, `douyin`, `aweme` -> `tiktok`
- `x`, `twitter`, `tweet` -> `x`

Unknown sources are accepted as `generic`.

## Response

The endpoint returns the same Agent result shape as normal case runs:

```json
{
  "case": {},
  "report": {},
  "evaluation": {},
  "trace": {}
}
```

The first trace step is `ingest_collection_payload`, followed by RAG retrieval, report generation, evaluation, and repair.

## Interview Explanation

Say this:

> The collection system is fixed, so I did not force it to match the Agent schema. I added an ingest API in the Agent service. The collection system can POST its existing payload, and the Agent side performs source-aware normalization for YouTube, TikTok, X, and generic sources. After normalization, the same RAG, Evaluator, Repair, Trace, and Benchmark modules are reused.
