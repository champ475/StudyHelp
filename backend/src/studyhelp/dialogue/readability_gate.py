"""Deterministic, per-turn readability gate (ARCHITECTURE.md D9): a
measurable Flesch-Kincaid check against a grade-appropriate reading-level
ceiling, not just a prompt instruction — Parra et al. 2026 found LLM tutor
responses need a *higher* reading level than human tutors' by default;
models don't self-correct for this without being forced to.

v2 (ARCHITECTURE.md D89): Flesch-Kincaid scores *prose*. Before scoring,

- every LaTeX math span (`$...$`, `\\(...\\)`, `\\[...\\]`) is replaced by
  the one-syllable word "this" — FK counting `\\frac{dy}{dx}` as a long
  polysyllabic word is noise, not reading difficulty;
- each word in the student's band vocabulary (`GradeProfile.
  technical_vocabulary`, e.g. "polynomial" for Class 9) is replaced by
  "term" — correct terminology a student at that level is expected to
  read shouldn't fail the gate for its syllable count.

Class 5's vocabulary list is empty and its messages contain no LaTeX, so
its score is unchanged by v2.
"""

import re
from collections.abc import Iterable

import textstat

_LATEX_SPAN = re.compile(r"\$\$.+?\$\$|\$.+?\$|\\\(.+?\\\)|\\\[.+?\\\]", re.DOTALL)


def prose_for_scoring(message: str, vocabulary: Iterable[str] = ()) -> str:
    text = _LATEX_SPAN.sub(" this ", message)
    words = sorted({w.lower() for w in vocabulary}, key=len, reverse=True)
    if words:
        pattern = re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b", re.IGNORECASE)
        text = pattern.sub("term", text)
    return text


def flesch_kincaid_grade(message: str, *, vocabulary: Iterable[str] = ()) -> float:
    return float(textstat.flesch_kincaid_grade(prose_for_scoring(message, vocabulary)))


def passes_readability(message: str, max_grade: float, *, vocabulary: Iterable[str] = ()) -> bool:
    return flesch_kincaid_grade(message, vocabulary=vocabulary) <= max_grade
