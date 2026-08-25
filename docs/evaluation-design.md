# Evaluation Design

## Objective

This Harness evaluates whether a content-safety Agent can produce grounded, structured, and replayable risk decisions. The target is not only final accuracy, but also evidence quality, traceability, and strategy comparability.

## Controlled Case Set

The current dataset contains 30 controlled cases across 9 categories:

- harmful_content
- hate_speech
- fraud
- medical_misinformation
- harassment
- minor_safety
- platform_abuse
- self_harm_related
- normal_content

Each case contains platform, title, subtitle, comments, keyframe descriptions, human label, risk type, and gold evidence.

## Evaluation Checks

The deterministic evaluator scores seven checks:

- `schema_completeness`: required report fields are present.
- `evidence_coverage`: generated evidence covers gold evidence.
- `evidence_grounded`: evidence exists in original case text.
- `label_consistency`: predicted risk level matches the human label.
- `risk_type_consistency`: predicted risk type matches the controlled label.
- `similar_case_coverage`: report includes retrieved historical cases.
- `recommendation_completeness`: recommendation is actionable and non-empty.

Final score is the mean of all checks. A case passes when score is at least 0.75 and evidence coverage is at least 0.5.

## Retrieval Design

The RAG layer retrieves two kinds of context:

- risk rules, used as policy-like decision references.
- historical cases, used as precedent-like examples.

Each candidate is scored with:

- keyword score
- token overlap score
- risk-type prior score
- Reciprocal Rank Fusion score

The final trace stores retrieval method, top-k count, candidate scores, and score signals.

## Agent Strategies

The benchmark compares three strategies:

- `no_rag`: weak baseline without retrieval.
- `strict_rag`: retrieval-augmented report generation without repair.
- `rag_repair`: retrieval-augmented generation plus evaluator-driven repair.

This turns the project from a static demo into an experiment harness that can compare prompts, retrieval parameters, and later model versions.

## Current Result

Measured on the 30-case controlled set:

- no_rag average score: 0.5845
- strict_rag average score: 0.9905
- rag_repair average score: 1.0000
- rag_repair uplift over no_rag: 0.4155

These are controlled-set results and should be described as such in resumes and interviews.

## Integration Boundary

The current implementation uses `MockPlatformAdapter`. To connect the existing content-safety platform without modifying it, implement a read-only adapter that maps existing APIs into the Harness contract:

- list cases
- get case detail
- get subtitles, comments, and keyframe descriptions
- get historical labels and review results
- get media metadata or file URLs

The evaluator, trace store, replay, and benchmark modules remain unchanged after replacing the adapter.
