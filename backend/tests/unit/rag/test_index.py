from pathlib import Path

import numpy as np
import pytest

from studyhelp.rag.index import FlatIndex


def _unit(vec: list[float]) -> np.ndarray:
    arr = np.array(vec, dtype=np.float32)
    return arr / np.linalg.norm(arr)


def test_query_ranks_by_cosine_similarity() -> None:
    ids = ["a", "b", "c"]
    vectors = np.stack([_unit([1, 0]), _unit([0, 1]), _unit([1, 1])])
    index = FlatIndex(ids=ids, vectors=vectors)

    matches = index.query(_unit([1, 0]), top_k=3)

    assert [m.passage_id for m in matches] == ["a", "c", "b"]
    assert matches[0].score == pytest.approx(1.0, abs=1e-5)
    assert matches[2].score == pytest.approx(0.0, abs=1e-5)


def test_query_respects_top_k() -> None:
    ids = ["a", "b", "c"]
    vectors = np.stack([_unit([1, 0]), _unit([0, 1]), _unit([1, 1])])
    index = FlatIndex(ids=ids, vectors=vectors)

    matches = index.query(_unit([1, 0]), top_k=1)

    assert len(matches) == 1
    assert matches[0].passage_id == "a"


def test_query_on_empty_index_returns_no_matches() -> None:
    index = FlatIndex(ids=[], vectors=np.empty((0, 2), dtype=np.float32))

    assert index.query(_unit([1, 0]), top_k=5) == []


def test_mismatched_ids_and_vectors_raises() -> None:
    with pytest.raises(ValueError, match="must match"):
        FlatIndex(ids=["a", "b"], vectors=np.zeros((1, 2), dtype=np.float32))


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    ids = ["p1", "p2"]
    vectors = np.stack([_unit([1, 0, 0]), _unit([0, 1, 0])])
    FlatIndex(ids=ids, vectors=vectors).save(tmp_path, "some_topic")

    loaded = FlatIndex.load(tmp_path, "some_topic")

    assert len(loaded) == 2
    matches = loaded.query(_unit([1, 0, 0]), top_k=1)
    assert matches[0].passage_id == "p1"
    assert matches[0].score == pytest.approx(1.0, abs=1e-5)
