"""Passage schema shared by both corpus-building scripts and runtime
retrieval — one flat, topic-agnostic shape for textbook excerpts and
solution-bank entries alike, so `retrieval.py` doesn't need to know which
source a passage came from beyond the `source` tag it cites back.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

PassageSource = Literal["textbook", "solution_bank"]


class Passage(BaseModel):
    id: str
    """Stable id, e.g. `"ch02_fractions#012"` or
    `"solution_bank.fractions_addition.learncbse#q3"` — used only for
    logging/citation, never shown to the child."""
    topic: str
    source: PassageSource
    chapter: int | None = None
    chapter_title: str | None = None
    ncert_class: int | None = None
    """Class whose book this passage came from (D94); `None` on corpus
    files built before the multi-class builder."""
    edition_id: str | None = None
    """`curriculum_editions.id` of the source book (D93/D94)."""
    citation: str
    """Human-readable provenance for logs, e.g. "NCERT Maths Mela Ch.2
    Fractions" or "learncbse.in, Ch.2 Q3 solution"."""
    text: str


class PassageFile(BaseModel):
    """One `rag_corpus/<topic>.json` file — all passages for a topic,
    textbook and solution-bank mixed together (the retrieval index treats
    them uniformly; `source`/`citation` on each `Passage` is what lets a
    caller tell them apart after the fact, not a pre-split at this layer)."""

    topic: str
    passages: list[Passage]
