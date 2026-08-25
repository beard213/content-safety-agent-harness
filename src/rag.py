from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from typing import Iterable


RRF_K = 60
EMBEDDING_DIM = 256
RETRIEVAL_METHOD = "hybrid_embedding_bm25_keyword_rrf_rerank"


def _case_text(case: dict) -> str:
    parts: list[str] = [
        str(case.get("title", "")),
        str(case.get("subtitle", "")),
        " ".join(str(item) for item in case.get("comments", [])),
        " ".join(str(item) for item in case.get("keyframe_descriptions", [])),
        str(case.get("risk_type", "")),
    ]
    return " ".join(parts).lower()


def _tokens(text: str) -> set[str]:
    return set(_token_list(text))


def _token_list(text: str) -> list[str]:
    normalized = text.lower()
    words = re.findall(r"[a-zA-Z0-9_]+", normalized)
    chinese_terms = re.findall(r"[一-鿿]{2,}", text)
    chinese_bigrams = [
        chunk[index : index + 2]
        for chunk in chinese_terms
        for index in range(max(len(chunk) - 1, 0))
    ]
    return [*words, *chinese_terms, *chinese_bigrams]


def _char_ngrams(text: str, min_n: int = 3, max_n: int = 5) -> list[str]:
    normalized = re.sub(r"\s+", " ", text.lower()).strip()
    compact = normalized.replace(" ", "_")
    grams: list[str] = []
    for token in _token_list(normalized):
        grams.append(f"tok:{token}")
    for n in range(min_n, max_n + 1):
        if len(compact) < n:
            continue
        grams.extend(f"ng{n}:{compact[index:index+n]}" for index in range(len(compact) - n + 1))
    return grams


def _hash_embedding(text: str, dim: int = EMBEDDING_DIM) -> dict[int, float]:
    vector: dict[int, float] = {}
    for gram in _char_ngrams(text):
        digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        index = value % dim
        sign = 1.0 if value & 1 else -1.0
        vector[index] = vector.get(index, 0.0) + sign
    norm = math.sqrt(sum(value * value for value in vector.values()))
    if norm <= 0:
        return {}
    return {index: value / norm for index, value in vector.items()}


def _cosine_sparse(left: dict[int, float], right: dict[int, float]) -> float:
    if not left or not right:
        return 0.0
    if len(left) > len(right):
        left, right = right, left
    return sum(value * right.get(index, 0.0) for index, value in left.items())


def _keyword_score(text: str, keywords: Iterable[str]) -> float:
    score = 0.0
    normalized = text.lower()
    for keyword in keywords:
        key = str(keyword).strip().lower()
        if not key:
            continue
        if key in normalized:
            score += 2.0
        key_tokens = _token_list(key)
        if key_tokens:
            overlap = len(set(key_tokens) & _tokens(normalized))
            score += overlap / len(set(key_tokens))
    return score


def _bm25_scores(query_tokens: list[str], candidate_texts: list[str], *, k1: float = 1.5, b: float = 0.75) -> list[float]:
    tokenized = [_token_list(text) for text in candidate_texts]
    doc_count = len(tokenized)
    if not query_tokens or not doc_count:
        return [0.0 for _ in candidate_texts]

    doc_freq: Counter[str] = Counter()
    for tokens in tokenized:
        doc_freq.update(set(tokens))
    avg_doc_len = sum(len(tokens) for tokens in tokenized) / max(doc_count, 1)
    query_counter = Counter(query_tokens)
    scores: list[float] = []
    for tokens in tokenized:
        frequencies = Counter(tokens)
        doc_len = len(tokens) or 1
        score = 0.0
        for token, query_weight in query_counter.items():
            tf = frequencies.get(token, 0)
            if tf <= 0:
                continue
            idf = math.log(1 + (doc_count - doc_freq[token] + 0.5) / (doc_freq[token] + 0.5))
            denominator = tf + k1 * (1 - b + b * doc_len / max(avg_doc_len, 1))
            score += query_weight * idf * (tf * (k1 + 1)) / denominator
        scores.append(score)
    max_score = max(scores) if scores else 0.0
    if max_score <= 0:
        return scores
    return [score / max_score for score in scores]


def _rank_map(scored: list[dict], signal: str) -> dict[str, int]:
    ordered = sorted(scored, key=lambda item: item["signals"].get(signal, 0.0), reverse=True)
    return {item["_candidate_id"]: index + 1 for index, item in enumerate(ordered)}


def _rerank_score(item: dict, query_text: str, query_tokens: set[str], candidate_text: str, risk_type: str) -> float:
    signals = item["signals"]
    lexical_overlap = 0.0
    candidate_tokens = _tokens(candidate_text)
    if query_tokens and candidate_tokens:
        lexical_overlap = len(query_tokens & candidate_tokens) / max(len(query_tokens), 1)
    type_bonus = 0.12 if risk_type and item.get("risk_type") == risk_type else 0.0
    evidence_bonus = min(signals.get("keyword_score", 0.0) * 0.025, 0.2)
    length_bonus = 0.03 if len(candidate_text) >= 24 else 0.0
    return (
        signals.get("embedding_score", 0.0) * 0.38
        + signals.get("bm25_score", 0.0) * 0.32
        + lexical_overlap * 0.18
        + type_bonus
        + evidence_bonus
        + length_bonus
    )


def _hybrid_retrieve(
    query_text: str,
    candidates: list[dict],
    *,
    top_k: int,
    candidate_id_field: str,
    candidate_text_fn,
    keyword_fn,
    risk_type: str = "",
) -> list[dict]:
    query_tokens_list = _token_list(query_text)
    query_tokens = set(query_tokens_list)
    query_embedding = _hash_embedding(query_text)
    candidate_texts = [candidate_text_fn(item) for item in candidates]
    bm25_scores = _bm25_scores(query_tokens_list, candidate_texts)

    scored: list[dict] = []
    for index, candidate in enumerate(candidates):
        item = dict(candidate)
        candidate_text = candidate_texts[index]
        candidate_embedding = _hash_embedding(candidate_text)
        keyword_score = _keyword_score(query_text, keyword_fn(candidate))
        embedding_score = max(0.0, _cosine_sparse(query_embedding, candidate_embedding))
        type_prior_score = 1.0 if risk_type and candidate.get("risk_type") == risk_type else 0.0
        item["_candidate_id"] = str(candidate.get(candidate_id_field) or index)
        item["_candidate_text"] = candidate_text
        item["signals"] = {
            "embedding_score": round(embedding_score, 4),
            "bm25_score": round(bm25_scores[index], 4),
            "keyword_score": round(keyword_score, 4),
            "type_prior_score": round(type_prior_score, 4),
        }
        scored.append(item)

    rank_signals = ["embedding_score", "bm25_score", "keyword_score", "type_prior_score"]
    ranks = {signal: _rank_map(scored, signal) for signal in rank_signals}
    for item in scored:
        candidate_id = item["_candidate_id"]
        rrf_score = sum(1 / (RRF_K + ranks[signal][candidate_id]) for signal in rank_signals)
        for signal in rank_signals:
            item["signals"][signal.replace("_score", "_rank")] = ranks[signal][candidate_id]
        item["signals"]["rrf_score"] = round(rrf_score, 6)
        rerank_score = _rerank_score(item, query_text, query_tokens, item["_candidate_text"], risk_type)
        item["signals"]["rerank_score"] = round(rerank_score, 4)

    rerank_ranks = _rank_map(scored, "rerank_score")
    for item in scored:
        candidate_id = item["_candidate_id"]
        item["signals"]["rerank_rank"] = rerank_ranks[candidate_id]
        item["score"] = round(item["signals"]["rerank_score"] * 100 + item["signals"]["rrf_score"] * 100, 4)
        item["retrieval_method"] = RETRIEVAL_METHOD
        del item["_candidate_id"]
        del item["_candidate_text"]
    return sorted(scored, key=lambda item: (item["signals"]["rerank_rank"], -item["score"]))[:top_k]


def retrieve_rules(case: dict, rules: list[dict], top_k: int = 3) -> list[dict]:
    query_text = _case_text(case)

    def candidate_text(rule: dict) -> str:
        return " ".join(
            [
                str(rule.get("risk_type", "")),
                str(rule.get("risk_level", "")),
                str(rule.get("description", "")),
                " ".join(str(keyword) for keyword in rule.get("keywords", [])),
            ]
        )

    return _hybrid_retrieve(
        query_text,
        rules,
        top_k=top_k,
        candidate_id_field="rule_id",
        candidate_text_fn=candidate_text,
        keyword_fn=lambda rule: rule.get("keywords", []),
        risk_type=str(case.get("risk_type") or ""),
    )


def retrieve_similar_cases(case: dict, historical_cases: list[dict], top_k: int = 3) -> list[dict]:
    query_text = _case_text(case)

    def candidate_text(history: dict) -> str:
        return " ".join(
            [
                str(history.get("summary", "")),
                " ".join(str(item) for item in history.get("evidence", [])),
                str(history.get("risk_type", "")),
                str(history.get("risk_level", "")),
            ]
        )

    return _hybrid_retrieve(
        query_text,
        historical_cases,
        top_k=top_k,
        candidate_id_field="case_id",
        candidate_text_fn=candidate_text,
        keyword_fn=lambda history: history.get("evidence", []),
        risk_type=str(case.get("risk_type") or ""),
    )


def _diagnostic_item(item: dict) -> dict:
    return {
        "id": item.get("rule_id") or item.get("case_id"),
        "risk_type": item.get("risk_type"),
        "risk_level": item.get("risk_level"),
        "score": item.get("score"),
        "retrieval_method": item.get("retrieval_method"),
        "signals": item.get("signals", {}),
    }


def build_rag_diagnostics(case: dict, rules: list[dict], historical_cases: list[dict], top_k: int = 3) -> dict:
    rule_hits = retrieve_rules(case, rules, top_k=top_k)
    similar_hits = retrieve_similar_cases(case, historical_cases, top_k=top_k)
    tokens = _tokens(_case_text(case))
    return {
        "case_id": case.get("case_id"),
        "retrieval_method": RETRIEVAL_METHOD,
        "query_token_count": len(tokens),
        "rule_top_k": len(rule_hits),
        "similar_case_top_k": len(similar_hits),
        "top_rule": _diagnostic_item(rule_hits[0]) if rule_hits else {},
        "top_similar_case": _diagnostic_item(similar_hits[0]) if similar_hits else {},
        "rules": [_diagnostic_item(item) for item in rule_hits],
        "similar_cases": [_diagnostic_item(item) for item in similar_hits],
    }
