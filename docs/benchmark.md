# Benchmark

## Metrics

The benchmark measures structured Agent output quality:

- `average_score`
- `pass_rate`
- `evidence_coverage_rate`
- `label_consistency_rate`
- `average_tool_calls`
- `average_latency_ms`
- `repair_activation_rate`

The score is produced by deterministic checks in `src/evaluator.py` and should not be described as production moderation accuracy.

## Run

```bash
python3 scripts/run_demo_benchmark.py
```

The command writes:

```text
reports/demo_benchmark_latest.json
reports/demo_benchmark_latest.html
reports/demo_benchmark_summary.json
```

## Public Result

The public demo uses 30 desensitized cases and demonstrates the evaluation harness. Internal real-data experiments should be kept private unless labels and media paths are fully desensitized.
