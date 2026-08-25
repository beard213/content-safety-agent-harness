# Architecture

## Goal

Build a measurable content-safety Agent workflow rather than a one-off prompt. The system separates input normalization, retrieval, report generation, evaluation, repair, trace persistence, and benchmark reporting.

## Components

- `platform_adapter.py`: `MockPlatformAdapter` for demo data and `RealPlatformAdapter` for read-only business API integration.
- `ingest.py`: normalizes external collector payloads into the Agent case schema.
- `rag.py`: Hybrid RAG retrieval with embedding recall, BM25 recall, keyword/rule recall, RRF fusion, and rerank.
- `agent.py`: orchestrates the Agent workflow and strategy-specific behavior.
- `evaluator.py`: deterministic report-quality evaluator.
- `benchmark.py`: multi-strategy benchmark aggregation and HTML/JSON report output.
- `trace_store.py`: JSON trace persistence and replay support.
- `server.py`: HTTP API and static dashboard server.

## Data Flow

```text
External Payload / Case ID
  -> Adapter or Ingest Normalizer
  -> retrieve_risk_rules
  -> retrieve_similar_cases
  -> generate_risk_report
  -> evaluate_report
  -> optional repair_report
  -> save trace
  -> benchmark/report/replay
```

## Strategy Modes

- `no_rag`: baseline report without retrieval context.
- `strict_rag`: retrieval context without evaluator repair.
- `rag_repair`: retrieval + evaluator + repair loop.
