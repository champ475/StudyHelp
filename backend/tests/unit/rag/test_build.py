"""Multi-class corpus builder (ARCHITECTURE.md D94): manifest validation,
the math-garble gate, and passage metadata. Uses a fake extractor and
temp files — never real textbook text (D83)."""

import json
from pathlib import Path

import pytest

from studyhelp.rag.build import (
    ChapterReport,
    RagManifest,
    build_textbook_passages,
    chunk_chapter_text,
    garble_ratio,
    load_manifests,
)
from studyhelp.rag.retrieval import _query_text

_PROSE = (
    "When two quantities are equal, you can do the same thing to both of them and they stay "
    "equal. This is the idea we use to find the value of an unknown number in an equation."
)


def _manifest(subdir: str = "class07") -> RagManifest:
    return RagManifest.model_validate(
        {
            "ncert_class": 7,
            "edition_id": "ncert.c07.ganita_prakash.2025",
            "citation_prefix": "NCERT Ganita Prakash Class 7",
            "textbook_subdir": subdir,
            "chapters": {
                "4": {"title": "Expressions using Letter-Numbers", "file": "ch04.pdf"},
                "5": {"title": "Parallel and Intersecting Lines", "file": "ch05.pdf"},
            },
            "topics": {"c07.letter_numbers": [4], "c07.lines": [5]},
        }
    )


def test_garble_ratio_separates_prose_from_broken_math() -> None:
    assert garble_ratio(_PROSE) == 0.0
    broken = _PROSE + " " + "�" * 20
    assert garble_ratio(broken) > 0.02


def test_chunking_drops_noise_and_bounds_size() -> None:
    chunks = chunk_chapter_text(["12\n\nReprint 2026-27\n\n" + _PROSE, ("This is one short sentence. " * 80).strip()])
    assert chunks[0] == _PROSE
    assert all(len(c) <= 700 for c in chunks)


def test_passages_carry_class_and_edition_and_skip_garbled_or_missing(tmp_path: Path) -> None:
    (tmp_path / "class07").mkdir()
    (tmp_path / "class07" / "ch04.pdf").write_bytes(b"%PDF-fake")
    (tmp_path / "class07" / "ch05.pdf").write_bytes(b"%PDF-fake")
    pages = {"ch04.pdf": [_PROSE], "ch05.pdf": [_PROSE + "" * 80]}
    reports: list[ChapterReport] = []
    manifest = _manifest()

    good = build_textbook_passages(
        manifest,
        "c07.letter_numbers",
        tmp_path,
        extractor=lambda path: pages[path.name],
        reports=reports,
    )
    garbled = build_textbook_passages(
        manifest, "c07.lines", tmp_path, extractor=lambda path: pages[path.name], reports=reports
    )
    assert garbled == []
    assert good[0]["ncert_class"] == 7
    assert good[0]["edition_id"] == "ncert.c07.ganita_prakash.2025"
    assert good[0]["id"] == "c07_ch04#0000"
    assert (
        good[0]["citation"] == "NCERT Ganita Prakash Class 7, Ch.4 Expressions using Letter-Numbers"
    )
    assert [r.status for r in reports] == ["ok", "garbled"]

    reports.clear()
    build_textbook_passages(manifest, "c07.lines", tmp_path / "nowhere", reports=reports)
    assert reports[0].status == "missing"


def test_manifest_topics_must_reference_known_chapters(tmp_path: Path) -> None:
    bad = _manifest().model_dump()
    bad["topics"] = {"c07.x": [9]}
    (tmp_path / "class07.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown chapters"):
        load_manifests(tmp_path)


def test_committed_manifests_load() -> None:
    root = Path(__file__).parents[3] / "src" / "studyhelp" / "seed" / "fixtures" / "rag_manifests"
    manifests = load_manifests(root)
    assert {m.ncert_class for m in manifests} >= {5}


def test_query_text_class_5_unchanged_and_grade_scoped_uses_topic_words() -> None:
    assert _query_text("compute_area", {"measure": "area", "length": 6}, {}) == "compute area area"
    assert (
        _query_text("compute_area", {"measure": "area"}, {}, topic="area_perimeter")
        == "compute area area"
    )
    assert (
        _query_text("equation_line", {"start": "2x + 3 = 7"}, {}, topic="c07.simple_equations")
        == "simple equations equation line"
    )
