# Collector Agent Upgrade — 2026-10-29

This release hardens the boundary between the foreign-media collector and the
Content Safety AgentEval Harness. It does not replace the existing RAG,
Evaluator, Repair, Trace, or Benchmark workflow.

## Delivered

- **Five-platform normalization:** YouTube, TikTok, X, Facebook, and Instagram
  are retained as distinct source profiles instead of silently treating the
  latter two as generic content.
- **Stable ingest identity:** standard collector IDs such as `sourceVideoId`
  are accepted. When an upstream payload lacks an ID, a deterministic content
  fingerprint is used instead of a random UUID.
- **Idempotent retries:** the service keys an ingest by source profile, source
  ID, and strategy (or an explicit idempotency key). A repeat delivery returns
  the completed Trace/report without running a second analysis.
- **Trace provenance:** persisted traces retain the ingest key, source profile,
  source ID, and collector job ID so collector failures can be reconciled with
  an Agent result.
- **Operational contract:** `GET /health` advertises availability and supported
  strategies; invalid JSON bodies, invalid request shapes, and unsupported
  strategies return a JSON `400` rather than an unhandled server error.

## Collector Payload Coverage

The collector sends title/description, ASR/OCR, keyframes, comments, media
object address, author identity, publication time, source URL, and job context.
The Agent normalizes the review-relevant fields while preserving source
provenance in its case and Trace. Media itself is not downloaded again by this
service.

## Verification

Unit and HTTP tests cover five-platform normalization, deterministic fallback
IDs, first delivery, idempotent repeat delivery, health response, and invalid
strategy rejection. See `docs/collection-ingest-api.md` for the request and
response contract.
