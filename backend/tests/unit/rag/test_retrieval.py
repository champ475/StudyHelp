import json
from pathlib import Path

import numpy as np
import pytest

from studyhelp import config
from studyhelp.calibration.artifact import rag_threshold
from studyhelp.rag import retrieval
from studyhelp.rag.index import FlatIndex


@pytest.fixture(autouse=True)
def _clear_corpus_cache() -> None:
    retrieval._load_topic_corpus.cache_clear()
    yield
    retrieval._load_topic_corpus.cache_clear()


def _write_topic_corpus(
    corpus_dir: Path, index_dir: Path, topic: str, passages: list[dict[str, object]]
) -> None:
    corpus_dir.mkdir(parents=True, exist_ok=True)
    (corpus_dir / f"{topic}.json").write_text(
        json.dumps({"topic": topic, "passages": passages}), encoding="utf-8"
    )
    if passages:
        # One-hot-ish synthetic vectors — deterministic, no real embedding
        # model needed for these tests (embed_one is monkeypatched below to
        # match, per-test).
        vectors = np.eye(len(passages), dtype=np.float32)
        ids = [p["id"] for p in passages]
        FlatIndex(ids=ids, vectors=vectors).save(index_dir, topic)


def _configure_dirs(monkeypatch: pytest.MonkeyPatch, corpus_dir: Path, index_dir: Path) -> None:
    monkeypatch.setenv("RAG_CORPUS_DIR", str(corpus_dir))
    monkeypatch.setenv("RAG_INDEX_DIR", str(index_dir))
    config.get_settings.cache_clear()


def test_missing_corpus_returns_no_context_not_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """subtraction_borrowing/decimals/boxes_sketches (ARCHITECTURE.md D82)
    never get a corpus file at all — this must fail open, not raise."""
    _configure_dirs(monkeypatch, tmp_path / "corpus", tmp_path / "index")

    result = retrieval.retrieve_textbook_context(
        topic="subtraction_borrowing",
        step_type="borrow_from_column",
        given={},
        correct_fields={"result_digit": 5},
    )

    assert result.text is None
    assert result.confidence == 0.0


def test_below_threshold_match_returns_no_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus_dir, index_dir = tmp_path / "corpus", tmp_path / "index"
    _configure_dirs(monkeypatch, corpus_dir, index_dir)
    _write_topic_corpus(
        corpus_dir,
        index_dir,
        "fractions_addition",
        [
            {"id": "p0", "topic": "fractions_addition", "source": "textbook",
             "citation": "NCERT Ch.2", "text": "some passage"},
            {"id": "p1", "topic": "fractions_addition", "source": "textbook",
             "citation": "NCERT Ch.2", "text": "another passage"},
        ],
    )
    # Raise the threshold above what any 45-degree-off query can reach
    # against a 2-passage orthonormal index (cosine similarity ~0.707 to
    # the nearer one), so this exercises "found a match, but not confident
    # enough" rather than "found nothing at all".
    monkeypatch.setenv("RAG_CONFIDENCE_THRESHOLD_OVERRIDE", "0.9")
    config.get_settings.cache_clear()
    monkeypatch.setattr(
        retrieval,
        "embed_one",
        lambda _text: np.array([0.70710678, 0.70710678], dtype=np.float32),
    )

    result = retrieval.retrieve_textbook_context(
        topic="fractions_addition", step_type="add_numerators", given={}, correct_fields={}
    )

    assert result.text is None
    assert result.confidence < rag_threshold()


def test_above_threshold_match_returns_context_and_citation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus_dir, index_dir = tmp_path / "corpus", tmp_path / "index"
    _configure_dirs(monkeypatch, corpus_dir, index_dir)
    passages = [
        {
            "id": "p0",
            "topic": "fractions_addition",
            "source": "textbook",
            "citation": "NCERT Maths Mela Class 5, Ch.2 Fractions",
            "text": "To add fractions with the same denominator, add the numerators.",
        }
    ]
    _write_topic_corpus(corpus_dir, index_dir, "fractions_addition", passages)
    monkeypatch.setattr(retrieval, "embed_one", lambda _text: np.array([1.0], dtype=np.float32))

    result = retrieval.retrieve_textbook_context(
        topic="fractions_addition", step_type="add_numerators", given={}, correct_fields={}
    )

    assert result.text == passages[0]["text"]
    assert result.citation == passages[0]["citation"]
    assert result.passage_id == "p0"
    assert result.confidence == pytest.approx(1.0, abs=1e-5)


def test_empty_passage_list_returns_no_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus_dir, index_dir = tmp_path / "corpus", tmp_path / "index"
    _configure_dirs(monkeypatch, corpus_dir, index_dir)
    _write_topic_corpus(corpus_dir, index_dir, "decimals", [])

    result = retrieval.retrieve_textbook_context(
        topic="decimals", step_type="align_decimal_point", given={}, correct_fields={}
    )

    assert result.text is None
    assert result.confidence == 0.0
