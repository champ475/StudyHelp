"""RAG textbook-grounding evaluation (ARCHITECTURE.md D83, D86).

Two layers, both standard:

1. **Retrieval quality** (BEIR-style IR metrics; Thakur et al. 2021): for
   every distinct retrieval query the runtime actually issues (one per seeded
   problem step whose topic has a corpus), the top-k passages are pooled and
   graded 0/1/2 by the offline judge (TREC-style pooling with LLM relevance
   judgments; Thomas et al. 2024, with a human-verified subset). Reported:
   Hit@k, MRR@k, nDCG@k (graded), Precision@1. The same graded pairs fit the
   isotonic cosine -> P(relevant) calibrator and the data-derived acceptance
   threshold.
2. **RAGAS** (Es et al. 2024; `ragas` library, version recorded in the
   artifact): on real generated turns that actually received textbook
   context — faithfulness, response relevancy, context precision
   (reference-free and with reference), context recall, context relevance,
   response groundedness. The reference answer for recall/precision-with-
   reference is the true misconception's `typical_mindset` +
   `explanation_strategy` from the misconception bank, i.e. what an ideal
   remediation would draw on.

No textbook text is written to any committed file (D83): committed outputs
carry passage ids and scores only.
"""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from studyhelp.evaluation.judge import Judge
from studyhelp.evaluation.llm_stages import LLMCaseResult
from studyhelp.logging import get_logger
from studyhelp.rag.embeddings import embed_one
from studyhelp.rag.retrieval import _load_topic_corpus, _query_text
from studyhelp.schemas.misconception import MisconceptionEntry
from studyhelp.schemas.step_schema import Problem

logger = get_logger(__name__)

RELEVANT_GRADE = 2
"""A passage counts as relevant for binary metrics (Hit, MRR, P@1, the
calibrator's label) only at grade 2 — it explains *this step's* concept —
matching what `generate()` actually needs from it."""


@dataclass(frozen=True)
class RetrievalQuery:
    topic: str
    step_type: str
    query: str
    situation: dict[str, Any]


@dataclass(frozen=True)
class JudgedHit:
    query: RetrievalQuery
    rank: int
    passage_id: str
    cosine: float
    grade: int


def build_queries(problems: list[Problem]) -> list[RetrievalQuery]:
    seen: set[tuple[str, str]] = set()
    out: list[RetrievalQuery] = []
    for problem in problems:
        topic = problem.ncert_ref.topic
        corpus = _load_topic_corpus(topic)
        if corpus is None or len(corpus.index) == 0:
            continue
        for node in problem.step_graph:
            query = _query_text(
                node.type, problem.given, node.expected_state, topic=problem.ncert_ref.topic
            )
            if (topic, query) in seen:
                continue
            seen.add((topic, query))
            labels = {k: v for k, v in problem.given.items() if isinstance(v, str)}
            out.append(
                RetrievalQuery(
                    topic=topic,
                    step_type=node.type,
                    query=query,
                    situation={
                        "topic": topic,
                        "step_being_taught": node.type.replace("_", " "),
                        "problem": problem.display_label,
                        "labels": labels,
                    },
                )
            )
    return out


async def judge_retrieval(
    queries: list[RetrievalQuery], *, judge: Judge, top_k: int
) -> list[JudgedHit]:
    async def one(q: RetrievalQuery) -> list[JudgedHit]:
        corpus = _load_topic_corpus(q.topic)
        assert corpus is not None
        matches = corpus.index.query(embed_one(q.query), top_k=top_k)
        hits = []
        for rank, match in enumerate(matches, start=1):
            passage = corpus.passages_by_id.get(match.passage_id)
            if passage is None:
                continue
            grade = await judge.relevance(situation=q.situation, passage=passage.text)
            hits.append(
                JudgedHit(
                    query=q,
                    rank=rank,
                    passage_id=match.passage_id,
                    cosine=round(match.score, 6),
                    grade=grade.grade,
                )
            )
        return hits

    nested = await asyncio.gather(*(one(q) for q in queries))
    return [h for group in nested for h in group]


def ir_metrics(hits: list[JudgedHit], *, top_k: int) -> dict[str, Any]:
    by_query: dict[tuple[str, str], list[JudgedHit]] = {}
    for h in hits:
        by_query.setdefault((h.query.topic, h.query.query), []).append(h)
    hit_at: dict[int, list[float]] = {k: [] for k in (1, 3, top_k)}
    rr: list[float] = []
    ndcg: list[float] = []
    for group in by_query.values():
        ranked = sorted(group, key=lambda h: h.rank)
        relevant_ranks = [h.rank for h in ranked if h.grade >= RELEVANT_GRADE]
        for k in hit_at:
            hit_at[k].append(1.0 if any(r <= k for r in relevant_ranks) else 0.0)
        rr.append(1.0 / relevant_ranks[0] if relevant_ranks else 0.0)
        gains = [h.grade for h in ranked[:top_k]]
        dcg = sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(gains))
        ideal = sorted(gains, reverse=True)
        idcg = sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(ideal))
        # Pool-based nDCG: the ideal ranking is over the judged pool, the
        # standard convention when full-corpus judgments don't exist.
        ndcg.append(dcg / idcg if idcg > 0 else 0.0)
    per_topic: dict[str, dict[str, float]] = {}
    for (topic, _q), group in by_query.items():
        top1 = min(group, key=lambda h: h.rank)
        stats = per_topic.setdefault(topic, {"queries": 0, "p_at_1": 0.0})
        stats["queries"] += 1
        stats["p_at_1"] += 1.0 if top1.grade >= RELEVANT_GRADE else 0.0
    for stats in per_topic.values():
        stats["p_at_1"] = round(stats["p_at_1"] / stats["queries"], 4)
    return {
        "queries": len(by_query),
        "judged_pairs": len(hits),
        "relevant_grade": RELEVANT_GRADE,
        **{f"hit_at_{k}": round(float(np.mean(v)), 4) for k, v in hit_at.items() if v},
        f"mrr_at_{top_k}": round(float(np.mean(rr)), 4) if rr else None,
        f"ndcg_at_{top_k}": round(float(np.mean(ndcg)), 4) if ndcg else None,
        "p_at_1": round(float(np.mean(hit_at[1])), 4) if hit_at[1] else None,
        "grade_distribution": {str(g): sum(1 for h in hits if h.grade == g) for g in (0, 1, 2)},
        "per_topic": per_topic,
    }


def _situation_text(result: LLMCaseResult) -> str:
    case = result.case
    return (
        f"A Class 5 student working on {case.topic.replace('_', ' ')} "
        f"(step: {case.step_type.replace('_', ' ')}) submitted {case.student} "
        f"where the correct step is {case.correct}. How should a tutor help them fix it?"
    )


def _reference_text(
    result: LLMCaseResult, misconceptions: dict[str, MisconceptionEntry]
) -> str | None:
    if result.case.true_misconception_id is None:
        return None
    entry = misconceptions.get(result.case.true_misconception_id)
    if entry is None:
        return None
    return f"{entry.typical_mindset} {entry.explanation_strategy}"


async def ragas_scores(
    results: list[LLMCaseResult],
    *,
    misconceptions: list[MisconceptionEntry],
    api_key: str,
    judge_model: str,
    embedding_model: str,
    cache_dir: str,
    concurrency: int,
) -> dict[str, Any]:
    """RAGAS metrics over every evaluated turn that actually received
    textbook context. Imported lazily: `ragas` is an optional `[eval]`
    dependency, never needed at runtime."""
    import ragas
    from openai import AsyncOpenAI
    from ragas.cache import DiskCacheBackend
    from ragas.embeddings import HuggingFaceEmbeddings
    from ragas.llms import llm_factory
    from ragas.metrics.collections import (
        AnswerRelevancy,
        ContextPrecisionWithoutReference,
        ContextPrecisionWithReference,
        ContextRecall,
        ContextRelevance,
        Faithfulness,
        ResponseGroundedness,
    )

    # Groq's OpenAI-compatible endpoint: ragas' instructor adapter can't
    # patch the native AsyncGroq client (checked against ragas 0.4.3).
    llm = llm_factory(
        judge_model,
        provider="openai",
        client=AsyncOpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1"),
        cache=DiskCacheBackend(cache_dir),
        temperature=0,
    )
    embeddings = HuggingFaceEmbeddings(model=embedding_model)
    by_id = {m.id: m for m in misconceptions}
    grounded = [r for r in results if r.textbook_context and r.message and not r.exhausted]

    metrics_no_ref = {
        "faithfulness": Faithfulness(llm=llm),
        "response_relevancy": AnswerRelevancy(llm=llm, embeddings=embeddings),
        "context_precision_without_reference": ContextPrecisionWithoutReference(llm=llm),
        "context_relevance": ContextRelevance(llm=llm),
        "response_groundedness": ResponseGroundedness(llm=llm),
    }
    metrics_ref = {
        "context_precision_with_reference": ContextPrecisionWithReference(llm=llm),
        "context_recall": ContextRecall(llm=llm),
    }
    semaphore = asyncio.Semaphore(concurrency)
    per_case: list[dict[str, Any]] = []

    async def score(name: str, metric: Any, kwargs: dict[str, Any]) -> float | None:
        async with semaphore:
            for attempt in range(4):
                try:
                    result = await metric.ascore(**kwargs)
                    value = float(result.value)
                    return None if math.isnan(value) else value
                except Exception as exc:  # noqa: BLE001 - ragas surfaces provider errors raw
                    logger.warning(
                        "ragas_metric_failed", metric=name, attempt=attempt, error=str(exc)[:200]
                    )
                    await asyncio.sleep(5 * (attempt + 1))
            return None

    async def one(r: LLMCaseResult) -> dict[str, Any]:
        assert r.textbook_context is not None and r.message is not None
        user_input = _situation_text(r)
        contexts = [r.textbook_context]
        args: dict[str, dict[str, Any]] = {
            "faithfulness": {"user_input": user_input, "response": r.message, "retrieved_contexts": contexts},
            "response_relevancy": {"user_input": user_input, "response": r.message},
            "context_precision_without_reference": {"user_input": user_input, "response": r.message, "retrieved_contexts": contexts},
            "context_relevance": {"user_input": user_input, "retrieved_contexts": contexts},
            "response_groundedness": {"response": r.message, "retrieved_contexts": contexts},
        }  # fmt: skip
        row: dict[str, Any] = {"origin": r.case.origin, "passage_id": r.textbook_passage_id}
        names = list(metrics_no_ref)
        values = await asyncio.gather(*(score(n, metrics_no_ref[n], args[n]) for n in names))
        row.update(dict(zip(names, values, strict=True)))
        reference = _reference_text(r, by_id)
        if reference is not None:
            ref_args: dict[str, dict[str, Any]] = {
                "context_precision_with_reference": {"user_input": user_input, "reference": reference, "retrieved_contexts": contexts},
                "context_recall": {"user_input": user_input, "reference": reference, "retrieved_contexts": contexts},
            }  # fmt: skip
            ref_names = list(metrics_ref)
            ref_values = await asyncio.gather(
                *(score(n, metrics_ref[n], ref_args[n]) for n in ref_names)
            )
            row.update(dict(zip(ref_names, ref_values, strict=True)))
        return row

    per_case = list(await asyncio.gather(*(one(r) for r in grounded)))
    summary: dict[str, Any] = {}
    for name in [*metrics_no_ref, *metrics_ref]:
        values = [row[name] for row in per_case if row.get(name) is not None]
        if values:
            arr = np.asarray(values, dtype=np.float64)
            summary[name] = {
                "mean": round(float(arr.mean()), 4),
                "std": round(float(arr.std(ddof=1)), 4) if arr.size > 1 else None,
                "n": int(arr.size),
            }
        else:
            summary[name] = {"mean": None, "std": None, "n": 0}
    return {
        "ragas_version": ragas.__version__,
        "judge_model": judge_model,
        "embedding_model": embedding_model,
        "evaluated_turns": len(grounded),
        "metrics": summary,
        "per_case": per_case,
    }
