# 内容质量审核 Agent · Quality Lab

标题写着“博物馆全年免费”，正文却限定“仅周三免费”。当审核员只能处理五条内容时，哪些应该先送审？这个项目把内容质量策略、文本分类、规则检索、证据校验和人工反馈串成一个可复现实验。

**[下载源码 ZIP](https://github.com/beard213/content-safety-agent-harness/archive/refs/heads/main.zip)** · [操作与实验设计](docs/quality-lab.md) · [原内容安全工作流](#content-safety-agenteval-harness)

解压后双击 **QualityLab.html**，无需联网或 API 密钥。先对比同一标题下的两条博物馆样本，再打开数量冲突复核，把名额从 5 调到 3，观察哪些内容排队。页面底部展示跨表达压力测试。

![标题质量审核实验室，含阈值、复核预算和逐条决策](docs/quality-lab.png)

## 如何工作

```text
标题和正文 → 规则检索 + 分类器 → 人工名额分配
                          ↘ 可选模型建议 → 引用校验 → 最多重试一次
人工复核 → 导出反馈 → 错误分组 → 候选规则 → 回归测试
```

分数只用于排序。任何模型都没有直接处罚内容的权限。网页用于模拟名额和回放，命令行用于训练、模型推理和批量评测。

## 60 秒复现

Python 3.11，基础演示仅依赖标准库。下列命令在仓库根目录执行。

```bash
python quality.py
python review.py "增开十趟列车" "车站公告增开两趟列车"
python audit.py data/challenge.csv
python -m unittest discover -s tests
```

## 为什么需要第二批样本

[原实验](reports/quality.json) 共 48 条合成数据，按主题拆成训练 24、验证 9、测试 15。验证集以漏报成本为误报 3 倍选阈值，最终为 0.50。下表仅统计 15 条测试样本。

| 方法 | 命中问题 | 误报 | 漏报 | F1 |
|---|---:|---:|---:|---:|
| 强词基线 | 4/5 | 4 | 1 | 0.615 |
| 逻辑回归 | 4/5 | 0 | 1 | 0.889 |

[另一批 18 条压力样本](reports/challenge.json) 暴露了模板依赖。原模型漏掉全部 8 条问题内容。简单的数字集合比较找回 2 条，但把“十元”和“10元”等正常表达也送审，产生 6 条误报。

针对错例增加中文数字归一化、同单位数量包含关系和范围、状态冲突规则后，18 条回归样本全部符合预期。这批样本已用于改规则，成绩不能外推。新策略需显式加 `--candidate` 才会用于单条审核。真实业务效果仍需独立盲测。

## 模型实验

**[中文预训练模型微调](reports/bert.json)**　用同一数据划分训练两层中文 RoBERTa 句对分类器。第 10 轮验证损失最低，之后出现过拟合迹象。默认阈值 0.50 时所有样本都预测为支持，虽然正确率有 10/15，却漏掉了全部问题。追加验证集选阈值实验，0.30 时命中 3/5、误报 4 条，F1 为 0.500。当前保留逻辑回归作为默认排序器。实验规模不足以判断两种模型在真实业务中的优劣。

**[Qwen2.5-0.5B-Instruct 输出校验](reports/prompts.json)**　每组 15 条。零样本组均未提供合格的标题引用，加入示例后判定字段不合格。检索组有 6 条无法解析为 JSON，另 9 条判定字段不合格。追加一次纠错仍为 0/15 通过。这个指标衡量严格输出契约，不能推断模型的语义正确率为零。默认路径保留人工复核。

**[缩短输出后，交换选项顺序](reports/choice.json)**　改由程序附上原文，只比较 A、B 两个选项的下一个 token 分数。交换选项后有 5/15 条判断发生变化。模型仍受选项顺序影响，因此没有接入自动处置。

| 诊断方式 | 命中问题 | 误报 | F1 |
|---|---:|---:|---:|
| A 表示支持 | 4/5 | 2 | 0.727 |
| B 表示支持 | 1/5 | 0 | 0.333 |
| 两种顺序的语义分差取平均 | 2/5 | 1 | 0.500 |

详见 [实验复现与运营流程](docs/quality-lab.md)。上述追加诊断沿用同一小批合成数据，未用新盲测集验证。模型权重、个人数据和运行密钥不随仓库发布。

## 内容安全工作流的评测修正

原有工作流继续支持采集接入、检索、证据修复、轨迹回放和基准测试。现已从检索、生成和修复输入中剔除人工标签、风险类别和标准证据。下方重新运行的 30 条安全报告评测与上面的标题分类任务分别计分。

---

## Content Safety AgentEval Harness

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
| strict_rag | 0.9262 | 73.33% | 85% | 83.33% | 5.00 |
| rag_repair | 0.9476 | 86.67% | 100% | 83.33% | 6.00 |

The controlled demo result demonstrates the harness and repair loop. It is not claimed as production moderation accuracy.

Gold annotations are used only for scoring. Changing them does not change the generated report (see tests/test_agent_workflow.py).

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
