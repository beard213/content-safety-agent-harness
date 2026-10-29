# Content Safety AgentEval Harness

A RAG-Evaluator-Repair agent evaluation harness for multimodal content safety moderation.

This project is not a generic chatbot RAG demo. It focuses on a practical Agent workflow for social-media content safety: retrieve risk rules and similar historical cases, generate a structured risk report, evaluate the report deterministically, repair weak outputs, save trace records, and compare strategies with a reproducible benchmark.

## Highlights

- **Hybrid RAG**: embedding recall, BM25 lexical recall, keyword/rule recall, RRF fusion, and rerank.
- **Agent workflow**: case detail -> retrieval -> risk report -> evaluator -> repair -> trace.
- **Evaluator**: checks schema completeness, evidence coverage, evidence groundedness, label consistency, risk-type consistency, similar-case coverage, and recommendation completeness.
- **Benchmark harness**: compares `no_rag`, `strict_rag`, and `rag_repair` strategies.
- **Trace replay**: saves tool-call steps, retrieval scores, report, evaluation result, and latency.
- **Collection ingest API**: accepts external collector payloads and normalizes them into Agent cases.
- **Collector-grade ingest reliability**: supports all five collector platforms, validates strategies, exposes `/health`, and reuses completed traces for idempotent retries.
- **Zero mandatory third-party runtime dependencies**: runs with the Python standard library.

## Architecture

```text
Case / Ingest Payload
  -> Case Schema / Adapter
  -> Hybrid RAG
       -> embedding recall
       -> BM25 recall
       -> keyword/rule recall
       -> RRF fusion
       -> rerank
  -> Structured Risk Report
  -> Evaluator
  -> Repair Loop
  -> Trace Store
  -> Benchmark / Replay / HTML Report
```

## Repository Layout

```text
data/                    Demo cases, risk rules, historical cases
src/                     Agent, RAG, evaluator, benchmark, server, adapters
src/web/                 Minimal browser dashboard
tests/                   Unit and workflow tests
docs/                    Architecture, benchmark, integration, resume notes
scripts/                 Demo benchmark and label-import utilities
reports/                 Generated benchmark summaries
traces/                  Runtime traces, ignored by git except .gitkeep
```

## Quick Start

```bash
python3 -m unittest discover -s tests -q
python3 scripts/run_demo_benchmark.py
python3 -m src.server --host 0.0.0.0 --port 8088
```

Open the dashboard:

```text
http://127.0.0.1:8088
```

## API

```text
GET  /api/cases
GET  /health
GET  /api/cases/{case_id}
POST /api/run/{case_id}
POST /api/agent/ingest
GET  /api/traces
GET  /api/traces/{trace_id}
POST /api/replay/{trace_id}
POST /api/benchmark
GET  /api/reports/latest
GET  /reports/benchmark_latest.html
```

## Hybrid RAG Design

The retrieval layer combines multiple retrieval signals instead of relying on only vector similarity or only keyword matching.

| Stage | Role |
| --- | --- |
| Embedding recall | Lightweight hashed n-gram embedding for semantic and fuzzy matching. |
| BM25 recall | Lexical term scoring for exact keyword and phrase signals. |
| Keyword/rule recall | Domain-specific risk-rule matching. |
| RRF fusion | Reciprocal Rank Fusion combines rankings from different retrievers. |
| Rerank | Reorders candidates using embedding score, BM25 score, keyword score, type prior, and evidence signals. |

Every retrieved rule or historical case includes traceable signals such as:

```text
embedding_score, bm25_score, keyword_score, type_prior_score,
embedding_rank, bm25_rank, keyword_rank, rrf_score, rerank_score, rerank_rank
```

## Benchmark Result

The public demo benchmark uses 30 desensitized content-safety cases.

| Strategy | Avg Score | Pass Rate | Evidence Coverage | Label Consistency | Avg Tool Calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| no_rag | 0.5845 | 0% | 95.0% | 26.67% | 3.00 |
| strict_rag | 0.9905 | 100% | 100% | 93.33% | 5.00 |
| rag_repair | 1.0000 | 100% | 100% | 100% | 6.00 |

The controlled demo result demonstrates the harness and repair loop. It is not claimed as production moderation accuracy.

In an internal offline experiment, 180 real collector-synced weak-labeled records were used for blind strategy comparison. The public repository does not include raw internal URLs or media object paths; it keeps only the reproducible harness and desensitized demo data.

## Why This Is An AgentEval Harness

The goal is to make content-safety Agent behavior measurable and replayable:

- `no_rag` provides an ablation baseline.
- `strict_rag` shows retrieval-only improvement.
- `rag_repair` shows the value of evaluator-driven repair.
- Trace records explain why a case was judged in a specific way.
- Benchmark reports make prompt/retrieval/repair strategy changes comparable.

## Existing System Integration

Two integration modes are supported:

1. **Read-only platform adapter**: maps existing case/rule/history APIs into the Harness schema.
2. **Collection ingest API**: accepts external collector payloads such as title, ASR/subtitle, comments, keyframe descriptions, media object URL, and strategy.

See:

- `docs/adapter-integration.md`
- `docs/collection-ingest-api.md`

The collector integration uses a stable source ID and idempotency key, so a network retry returns
the prior Agent result instead of creating duplicate traces or rerunning the repair loop.

## Resume Name

**基于 RAG-Evaluator-Repair 的多模态内容安全研判智能体｜Python / RAG / Agent / Benchmark**

See `docs/resume.md` for resume bullets and interview explanation.

## Safety Notes

This public version uses desensitized demo data. Runtime traces, private collector exports, server logs, `.env`, and real media URLs are intentionally ignored by git.
