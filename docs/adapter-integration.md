# Existing Platform Adapter Integration

## Goal

The Harness should not modify the existing content-safety platform. It connects through read-only APIs and normalizes platform data into the AgentEval case schema.

## Required Read-Only APIs

The existing Spring Boot system can expose or reuse these endpoints:

| Harness Endpoint Key | Example Path | Purpose |
| --- | --- | --- |
| `cases` | `/api/review/cases` | List review cases for benchmark or manual inspection. |
| `case_detail` | `/api/review/cases/{case_id}` | Fetch title, subtitle, comments, keyframes, labels, and media URL. |
| `rules` | `/api/risk-rules` | Fetch risk rules and keyword/policy descriptions. |
| `historical_cases` | `/api/review/history` | Fetch historical labeled cases for similar-case retrieval. |

## Normalized Case Schema

`RealPlatformAdapter` maps common backend field names into this schema:

```json
{
  "case_id": "case_001",
  "platform": "youtube",
  "title": "content title",
  "subtitle": "asr or ocr text",
  "comments": ["comment text"],
  "keyframe_descriptions": ["keyframe description"],
  "human_label": "high_risk",
  "risk_type": "fraud",
  "gold_evidence": ["evidence span"],
  "media_url": "https://minio.example/bucket/object"
}
```

Supported source aliases include:

- `id`, `contentId` -> `case_id`
- `label`, `riskLevel` -> `human_label`
- `riskType`, `category` -> `risk_type`
- `asrText`, `ocrText` -> `subtitle`
- `commentTexts` -> `comments`
- `keyframes`, `frames` -> `keyframe_descriptions`
- `mediaUrl`, `minioUrl` -> `media_url`

## Interview Explanation

Say this:

> I did not change the original Spring Boot content-safety system. I added a read-only `RealPlatformAdapter` outside it. The adapter calls existing APIs for review cases, rules, history, and media metadata, then converts them into the Harness schema. Because the Agent, Evaluator, Trace, and Benchmark only depend on the normalized schema, the same Harness can run on mock data or real platform data.

If asked why this is better than direct database access:

> Direct database access would couple the Harness to MySQL table structures and production schema changes. A read-only API adapter keeps the boundary stable, avoids write risk, and lets the original system remain the source of truth.
