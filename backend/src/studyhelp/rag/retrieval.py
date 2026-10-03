"""Runtime entry point for the RAG textbook-grounding stage
(ARCHITECTURE.md D83) — `retrieve_textbook_context()` is the only function
`dialogue/orchestrator.py` calls into this package.

Confidence-gated and fail-open by design: a missing corpus/index (the three
topics with no real textbook match at all — D82 — or simply a dev
environment that hasn't run the build scripts) and a below-threshold match
are handled identically, both returning `text=None`. Callers never need to
branch on *why* there was no context, only on whether there was one.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from studyhelp.calibration.artifact import rag_threshold
from studyhelp.config import get_settings
from studyhelp.curriculum.ids import is_grade_scoped, topic_slug
from studyhelp.logging import get_logger
from studyhelp.rag.corpus import Passage, PassageFile
from studyhelp.rag.embeddings import embed_one
from studyhelp.rag.index import FlatIndex

logger = get_logger(__name__)


@dataclass(frozen=True)
class RetrievalResult:
    text: str | None
    confidence: float
    citation: str | None = None
    passage_id: str | None = None
    has_corpus: bool = True
    """False when the topic has no corpus/index at all (D82's three topics,
    or an unbuilt dev checkout) — distinct from a built corpus whose best
    match simply scored low."""
    top_passage_id: str | None = None
    """Top-1 passage id even when below threshold (and so not passed to
    `generate()`) — the evaluation scripts need it to label relevance."""


@dataclass(frozen=True)
class _TopicCorpus:
    index: FlatIndex
    passages_by_id: dict[str, Passage]


def _backend_root() -> Path:
    # rag/retrieval.py -> studyhelp -> src -> backend
    return Path(__file__).resolve().parents[3]


@lru_cache
def _load_topic_corpus(topic: str) -> _TopicCorpus | None:
    settings = get_settings()
    root = _backend_root()
    corpus_path = root / settings.rag_corpus_dir / f"{topic}.json"
    index_dir = root / settings.rag_index_dir
    try:
        passage_file = PassageFile.model_validate_json(corpus_path.read_text(encoding="utf-8"))
        index = FlatIndex.load(index_dir, topic)
    except FileNotFoundError:
        logger.info("rag_corpus_not_built_for_topic", topic=topic)
        return None
    return _TopicCorpus(
        index=index, passages_by_id={p.id: p for p in passage_file.passages}
    )


def _query_text(
    step_type: str,
    given: dict[str, Any],
    correct_fields: dict[str, Any],
    *,
    topic: str | None = None,
) -> str:
    """Deliberately excludes numeric values (`given`'s numbers,
    `correct_fields` entirely) — measured directly against this corpus
    (sentence-transformers/all-MiniLM-L6-v2) during development: a query
    embedding a raw "field: 3, field: 7"-style numeric dump scored *lower*
    cosine similarity against genuinely on-topic prose (~0.26-0.35) than
    the bare topical phrase alone (~0.57-0.73) — numbers add no semantic
    signal for this model and dilute the topical words that do. `given`'s
    non-numeric (string) entries are kept: for a topic whose chapter mixes
    more than one operation under one `step_type` (e.g. `write_final_answer`
    shared across 6 topics, `given.measure`/`given.op` distinguishing
    area-vs-perimeter or multiply-vs-divide — same ambiguity `step_family.py`
    exists to resolve), those short category labels are exactly the kind of
    topical word this model handles well."""
    step_words = step_type.replace("_", " ")
    if topic is not None and is_grade_scoped(topic):
        # Classes 6–12 (D94): `given` strings are maths (`"2x + 3 = 7"`),
        # which this embedding model reads as noise, and engine step types
        # are generic (`equation_line`). The grade-scoped topic slug is the
        # topical phrase ("simple equations"). Class 5 keeps the exact query
        # its D86 retrieval threshold was calibrated on.
        return f"{topic_slug(topic).replace('_', ' ')} {step_words}".strip()
    given_labels = " ".join(str(v) for v in given.values() if isinstance(v, str))
    return f"{step_words} {given_labels}".strip()


def retrieve_textbook_context(
    *,
    topic: str,
    step_type: str,
    given: dict[str, Any],
    correct_fields: dict[str, Any],
) -> RetrievalResult:
    corpus = _load_topic_corpus(topic)
    if corpus is None or len(corpus.index) == 0:
        return RetrievalResult(text=None, confidence=0.0, has_corpus=False)

    query_vector = embed_one(_query_text(step_type, given, correct_fields, topic=topic))
    matches = corpus.index.query(query_vector, top_k=1)
    if not matches:
        return RetrievalResult(text=None, confidence=0.0)

    best = matches[0]
    # Data-derived threshold from the calibration artifact when present
    # (D86), else the configured fallback.
    threshold = rag_threshold()
    if best.score < threshold:
        logger.info(
            "rag_retrieval_below_threshold",
            topic=topic,
            step_type=step_type,
            score=round(best.score, 4),
            threshold=threshold,
        )
        return RetrievalResult(text=None, confidence=best.score, top_passage_id=best.passage_id)

    passage = corpus.passages_by_id.get(best.passage_id)
    if passage is None:
        # Index/corpus files drifted out of sync (rebuilt independently) —
        # fail open rather than crash the dialogue turn over a stale index.
        logger.warning("rag_index_corpus_mismatch", topic=topic, passage_id=best.passage_id)
        return RetrievalResult(text=None, confidence=0.0)

    return RetrievalResult(
        text=passage.text,
        confidence=best.score,
        citation=passage.citation,
        passage_id=passage.id,
        top_passage_id=passage.id,
    )
