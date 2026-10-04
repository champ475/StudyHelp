"""Corpus building (ARCHITECTURE.md D83, generalised to Classes 5–12 by
D94): manifest-driven chapter → topic mapping, PDF text extraction behind
a pluggable backend, chunking, and a *math-garble* quality check.

Why the garble check exists (plan flaw 21): `pypdf` extracts the plain
prose of Class 5's book well, but upper-grade books are dense with
fractions, exponents, radicals and integrals set in math fonts, which
`pypdf` routinely emits as private-use glyphs, replacement characters or
detached sub/superscripts. Embedding that silently would poison grounding
for exactly the classes that need it most. The builder therefore scores
every chapter and refuses (reports, skips) chapters above the threshold
unless a math-aware extractor is configured — a decision that needs
Arnav (Marker/Nougat locally vs a Mathpix key; plan Part C #2).

Manifests (`seed/fixtures/rag_manifests/class<NN>.json`) are committed —
they hold only chapter numbers, titles, filenames and topic mappings,
never textbook text (D83's copyright posture: raw PDFs and every derived
corpus/index file stay gitignored).
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, Field

from studyhelp.rag.glyphs import normalize_math_glyphs

_MIN_CHUNK_CHARS = 120
_MAX_CHUNK_CHARS = 700
GARBLE_THRESHOLD = 0.02
"""Max fraction of suspicious characters a chapter's extracted text may
contain before it's treated as math-garbled (see `garble_ratio`). Class 5's
prose-heavy chapters score well under 0.5%."""


class ManifestChapter(BaseModel):
    title: str
    file: str


class RagManifest(BaseModel):
    ncert_class: int
    edition_id: str
    citation_prefix: str
    """e.g. "NCERT Maths Mela Class 5"."""
    textbook_subdir: str = ""
    """Relative to `data/ncert_raw/textbook/` — "" for Class 5's original
    flat layout, `class06` etc. for the rest."""
    chapters: dict[int, ManifestChapter]
    topics: dict[str, list[int]] = Field(default_factory=dict)


def load_manifests(directory: Path) -> list[RagManifest]:
    manifests = []
    for path in sorted(directory.glob("*.json")):
        manifest = RagManifest.model_validate(json.loads(path.read_text(encoding="utf-8")))
        for topic, chapters in manifest.topics.items():
            missing = [c for c in chapters if c not in manifest.chapters]
            if missing:
                raise ValueError(
                    f"{path.name}: topic {topic} references unknown chapters {missing}"
                )
        manifests.append(manifest)
    return manifests


# --- extraction -------------------------------------------------------------------

PageExtractor = Callable[[Path], list[str]]


def extract_pages_pypdf(pdf_path: Path) -> list[str]:
    import logging

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    reader = PdfReader(str(pdf_path))
    # Symbol-font codes, bracket pieces and stray control spaces map back
    # to real characters (D107) before the garble gate scores the text.
    return [normalize_math_glyphs(page.extract_text() or "") for page in reader.pages]


EXTRACTORS: dict[str, PageExtractor] = {"pypdf": extract_pages_pypdf}
"""A math-aware backend (Marker / Nougat / Mathpix) registers here once
Arnav picks one; until then only `pypdf` exists and garbled chapters are
skipped, never embedded."""


def garble_ratio(text: str) -> float:
    """Fraction of characters that are a sign of broken math extraction:
    private-use-area glyphs, U+FFFD, control characters other than
    whitespace, and lone combining marks."""
    if not text:
        return 0.0
    suspicious = 0
    for ch in text:
        if ch in "\n\r\t ":
            continue
        category = unicodedata.category(ch)
        if ch == "�" or category in ("Co", "Cs", "Cn") or (category == "Cc") or category == "Mn":
            suspicious += 1
    return suspicious / len(text)


# --- chunking ------------------------------------------------------------------------


def _split_long_paragraph(paragraph: str) -> list[str]:
    sentences = re.split(r"(?<=[.?!])\s+", paragraph)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        candidate = f"{current} {sentence}".strip()
        if len(candidate) > _MAX_CHUNK_CHARS and current:
            chunks.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def chunk_chapter_text(pages: list[str]) -> list[str]:
    """Paragraph-first chunking: split each page on blank lines, drop noise
    (page numbers, running headers, QR artifacts), then re-split so every
    chunk lands in an embedding-friendly size band."""
    raw_paragraphs: list[str] = []
    for page_text in pages:
        for para in re.split(r"\n\s*\n", page_text):
            cleaned = re.sub(r"\s+", " ", para).strip()
            if len(cleaned) < _MIN_CHUNK_CHARS:
                continue
            if re.fullmatch(r"[\d\s.,]+", cleaned):
                continue
            raw_paragraphs.append(cleaned)
    chunks: list[str] = []
    for para in raw_paragraphs:
        if len(para) <= _MAX_CHUNK_CHARS:
            chunks.append(para)
        else:
            chunks.extend(_split_long_paragraph(para))
    return chunks


# --- passages --------------------------------------------------------------------------


class ChapterReport(BaseModel):
    ncert_class: int
    chapter: int
    file: str
    status: str  # "ok" | "missing" | "garbled"
    garble_ratio: float = 0.0
    chunks: int = 0


def build_textbook_passages(
    manifest: RagManifest,
    topic: str,
    textbook_root: Path,
    *,
    extractor: PageExtractor = extract_pages_pypdf,
    garble_threshold: float = GARBLE_THRESHOLD,
    reports: list[ChapterReport] | None = None,
) -> list[dict[str, object]]:
    passages: list[dict[str, object]] = []
    for number in manifest.topics.get(topic, []):
        chapter = manifest.chapters[number]
        pdf_path = textbook_root / manifest.textbook_subdir / chapter.file
        if not pdf_path.exists():
            if reports is not None:
                reports.append(
                    ChapterReport(
                        ncert_class=manifest.ncert_class,
                        chapter=number,
                        file=chapter.file,
                        status="missing",
                    )
                )
            continue
        pages = extractor(pdf_path)
        ratio = garble_ratio("".join(pages))
        if ratio > garble_threshold:
            if reports is not None:
                reports.append(
                    ChapterReport(
                        ncert_class=manifest.ncert_class,
                        chapter=number,
                        file=chapter.file,
                        status="garbled",
                        garble_ratio=round(ratio, 4),
                    )
                )
            continue
        chunks = chunk_chapter_text(pages)
        stem = chapter.file.removesuffix(".pdf")
        prefix = f"c{manifest.ncert_class:02d}_{stem}" if manifest.textbook_subdir else stem
        for i, text in enumerate(chunks):
            passages.append(
                {
                    "id": f"{prefix}#{i:04d}",
                    "topic": topic,
                    "source": "textbook",
                    "chapter": number,
                    "chapter_title": chapter.title,
                    "ncert_class": manifest.ncert_class,
                    "edition_id": manifest.edition_id,
                    "citation": f"{manifest.citation_prefix}, Ch.{number} {chapter.title}",
                    "text": text,
                }
            )
        if reports is not None:
            reports.append(
                ChapterReport(
                    ncert_class=manifest.ncert_class,
                    chapter=number,
                    file=chapter.file,
                    status="ok",
                    garble_ratio=round(ratio, 4),
                    chunks=len(chunks),
                )
            )
    return passages


def build_solution_bank_passages(
    topic: str, solution_bank_dir: Path, *, ncert_class: int | None = None
) -> list[dict[str, object]]:
    path = solution_bank_dir / f"{topic}.json"
    if not path.exists():
        return []
    entries = json.loads(path.read_text(encoding="utf-8"))
    return [
        {
            "id": f"solution_bank.{topic}#{i:04d}",
            "topic": topic,
            "source": "solution_bank",
            "chapter": entry.get("chapter"),
            "chapter_title": entry.get("chapter_title"),
            "ncert_class": ncert_class,
            "citation": entry["citation"],
            "text": entry["text"],
        }
        for i, entry in enumerate(entries)
    ]
