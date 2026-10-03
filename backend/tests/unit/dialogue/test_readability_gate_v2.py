"""Readability gate v2 (ARCHITECTURE.md D89): maths spans and band
vocabulary are excluded from Flesch-Kincaid scoring; Class 5 scoring is
unchanged."""

import textstat

from studyhelp.curriculum.profiles import profile_for_class
from studyhelp.dialogue.readability_gate import (
    flesch_kincaid_grade,
    passes_readability,
    prose_for_scoring,
)


def test_plain_class_5_message_scores_exactly_as_before() -> None:
    message = "Look at the tens column again. How many tens are there before you borrow?"
    assert flesch_kincaid_grade(message) == float(textstat.flesch_kincaid_grade(message))


def test_latex_spans_are_replaced_before_scoring() -> None:
    message = r"Look at $\frac{dy}{dx} = 3x^2 + \sqrt{2}$ again. What changes?"
    assert "frac" not in prose_for_scoring(message)
    assert "this" in prose_for_scoring(message)


def test_band_vocabulary_is_not_penalised() -> None:
    message = (
        "A polynomial is a sum of terms. Look at the degree of each polynomial. "
        "Which coordinate changes when you move along the perpendicular line?"
    )
    profile = profile_for_class(9)
    raw = flesch_kincaid_grade(message)
    adjusted = flesch_kincaid_grade(message, vocabulary=profile.technical_vocabulary)
    assert adjusted < raw
    assert passes_readability(
        message, profile.readability_ceiling, vocabulary=profile.technical_vocabulary
    )


def test_vocabulary_match_is_whole_word_and_case_insensitive() -> None:
    text = prose_for_scoring("Polynomials and polynomial-like things.", ["polynomial"])
    assert text.startswith("Polynomials")  # not a whole-word match of the singular
    assert "term-like" in text
