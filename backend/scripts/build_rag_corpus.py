"""Build `rag_corpus/<topic>.json` passage files from the local NCERT
textbook PDFs (and, if present, a scraped solution-bank JSON per topic) —
ARCHITECTURE.md D83. Idempotent and safe to re-run; regenerates every
committed... no, gitignored (D83) corpus file from scratch each time.

Source layout expected (both gitignored, never committed — D83):
  backend/data/ncert_raw/textbook/ch<NN>_<slug>.pdf   — one file per chapter
  backend/data/ncert_raw/solution_bank/<topic>.json   — optional, produced
      by a separate scraping pass; list of {"citation": str, "text": str}
      objects. Missing file simply means the topic's corpus is
      textbook-only, not an error.

Run: `python scripts/build_rag_corpus.py` from `backend/`.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path

from pypdf import PdfReader

# pypdf logs a "fontTools is required..." warning per glyph-mapping lookup on
# these PDFs' embedded Type1 fonts — harmless (falls back to a simpler
# mapping) but extremely noisy; text extraction quality is unaffected.
logging.getLogger("pypdf").setLevel(logging.ERROR)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEXTBOOK_DIR = BACKEND_ROOT / "data" / "ncert_raw" / "textbook"
SOLUTION_BANK_DIR = BACKEND_ROOT / "data" / "ncert_raw" / "solution_bank"
CORPUS_DIR = BACKEND_ROOT / "src" / "studyhelp" / "seed" / "fixtures" / "rag_corpus"

# Chapter metadata for the current "Maths Mela" edition (ARCHITECTURE.md D82).
CHAPTER_TITLES: dict[int, str] = {
    1: "We the Travellers—I",
    2: "Fractions",
    3: "Angles as Turns",
    4: "We the Travellers—II",
    5: "Far and Near",
    6: "The Dairy Farm",
    7: "Shapes and Patterns",
    8: "Weight and Capacity",
    9: "Coconut Farm",
    10: "Symmetrical Designs",
    11: "Grandmother's Quilt",
    12: "Racing Seconds",
    13: "Animal Jumps",
    14: "Maps and Locations",
    15: "Data Through Pictures",
}

CHAPTER_FILENAMES: dict[int, str] = {
    1: "ch01_we_the_travellers_1.pdf",
    2: "ch02_fractions.pdf",
    3: "ch03_angles_as_turns.pdf",
    4: "ch04_we_the_travellers_2.pdf",
    5: "ch05_far_and_near.pdf",
    6: "ch06_the_dairy_farm.pdf",
    7: "ch07_shapes_and_patterns.pdf",
    8: "ch08_weight_and_capacity.pdf",
    9: "ch09_coconut_farm.pdf",
    10: "ch10_symmetrical_designs.pdf",
    11: "ch11_grandmothers_quilt.pdf",
    12: "ch12_racing_seconds.pdf",
    13: "ch13_animal_jumps.pdf",
    14: "ch14_maps_and_locations.pdf",
    15: "ch15_data_through_pictures.pdf",
}

# Topic -> chapter(s), per the ARCHITECTURE.md D82 remap. subtraction_borrowing,
# decimals, and boxes_sketches are deliberately absent: no real chapter match
# in this edition, so they get no corpus file at all (rag/retrieval.py's
# `_load_topic_corpus` treats a missing file as "no context available",
# identical to a below-threshold match).
TOPIC_CHAPTERS: dict[str, list[int]] = {
    "fractions_addition": [2],
    "shapes_angles": [3],
    "symmetry": [10],
    "patterns": [7],
    "mapping": [14],
    "area_perimeter": [11],
    "how_many_squares": [11],
    "smart_charts": [15],
    "lcm_hcf": [13],
    "measurement": [5, 8, 12],
    "multiplication_division": [6, 9],
}

_MIN_CHUNK_CHARS = 120
_MAX_CHUNK_CHARS = 700


def extract_pages(pdf_path: Path) -> list[str]:
    reader = PdfReader(str(pdf_path))
    return [page.extract_text() or "" for page in reader.pages]


def _split_long_paragraph(paragraph: str) -> list[str]:
    """Break an over-long paragraph on sentence boundaries into
    `_MAX_CHUNK_CHARS`-ish pieces — good enough for retrieval-quality
    chunking, not intended as general-purpose NLP sentence splitting."""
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
    """Paragraph-first chunking: split each page on blank-line boundaries,
    drop noise (page numbers, running headers/footers, bare QR-code
    artifacts), then re-merge/re-split so every chunk lands in a reasonable
    embedding-friendly size band."""
    raw_paragraphs: list[str] = []
    for page_text in pages:
        for para in re.split(r"\n\s*\n", page_text):
            cleaned = re.sub(r"\s+", " ", para).strip()
            if len(cleaned) < _MIN_CHUNK_CHARS:
                continue  # drops page numbers, "Reprint 2026-27", short headers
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


def build_textbook_passages(topic: str, chapters: list[int]) -> list[dict[str, object]]:
    passages: list[dict[str, object]] = []
    for chapter in chapters:
        filename = CHAPTER_FILENAMES[chapter]
        pdf_path = TEXTBOOK_DIR / filename
        if not pdf_path.exists():
            print(f"  [skip] {pdf_path} not found", file=sys.stderr)
            continue
        title = CHAPTER_TITLES[chapter]
        pages = extract_pages(pdf_path)
        for i, chunk_text in enumerate(chunk_chapter_text(pages)):
            passages.append(
                {
                    "id": f"{filename.removesuffix('.pdf')}#{i:04d}",
                    "topic": topic,
                    "source": "textbook",
                    "chapter": chapter,
                    "chapter_title": title,
                    "citation": f"NCERT Maths Mela Class 5, Ch.{chapter} {title}",
                    "text": chunk_text,
                }
            )
    return passages


def build_solution_bank_passages(topic: str) -> list[dict[str, object]]:
    path = SOLUTION_BANK_DIR / f"{topic}.json"
    if not path.exists():
        return []
    entries = json.loads(path.read_text(encoding="utf-8"))
    passages: list[dict[str, object]] = []
    for i, entry in enumerate(entries):
        passages.append(
            {
                "id": f"solution_bank.{topic}#{i:04d}",
                "topic": topic,
                "source": "solution_bank",
                "chapter": entry.get("chapter"),
                "chapter_title": entry.get("chapter_title"),
                "citation": entry["citation"],
                "text": entry["text"],
            }
        )
    return passages


def main() -> None:
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    for topic, chapters in TOPIC_CHAPTERS.items():
        passages = build_textbook_passages(topic, chapters)
        passages.extend(build_solution_bank_passages(topic))
        out_path = CORPUS_DIR / f"{topic}.json"
        out_path.write_text(
            json.dumps({"topic": topic, "passages": passages}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"{topic}: {len(passages)} passages -> {out_path.relative_to(BACKEND_ROOT)}")


if __name__ == "__main__":
    main()
