"""Math-glyph normalisation (ARCHITECTURE.md D107): the encodings that made
the garble gate reject six chapters map back to real characters."""

from studyhelp.rag.build import garble_ratio
from studyhelp.rag.glyphs import normalize_math_glyphs


def test_symbol_font_codes_become_operators_and_greek() -> None:
    raw = "sine of  A  BC/AC,     2  3"
    assert normalize_math_glyphs(raw) == "sine of ∠ A = BC/AC, θ + α - 2 × 3"


def test_bracket_pieces_collapse_to_one_bracket_each() -> None:
    matrix = " 1 2 3 4 "
    assert normalize_math_glyphs(matrix) == "[ 1 2 3 4 ]"
    paren = " x "
    assert normalize_math_glyphs(paren) == "( x )"


def test_bell_is_a_word_space_and_the_result_passes_the_gate() -> None:
    text = normalize_math_glyphs("Using\x07this,\x07state\x07how")
    assert text == "Using this, state how"
    assert garble_ratio(text) == 0.0


def test_ordinary_text_is_unchanged() -> None:
    text = "In △ABC, ∠A = 60° and 2x + 3 = 7."
    assert normalize_math_glyphs(text) == text
