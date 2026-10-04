import pytest
import sympy

from studyhelp.mathexpr import ExprValue, RelationValue, SequenceValue, parse_text, render_text
from studyhelp.mathexpr.forms import literal_fraction
from studyhelp.mathexpr.limits import MathInputTooLargeError


@pytest.mark.parametrize(
    ("source", "rendered"),
    [
        ("2x + 3 = 7", "2x + 3 = 7"),
        ("x = 7/2", "x = 7/2"),
        ("4/6", "4/6"),
        ("2(x+1)", "2(x + 1)"),
        ("-x^2+3x-5", "-x^2 + 3x - 5"),
        ("sqrt(8)", "sqrt(8)"),
        ("√8", "sqrt(8)"),
        ("3x - x", "3x - x"),
        ("2.50", "2.5"),
        ("x <= 4", "x <= 4"),
        ("x ≥ 4", "x >= 4"),
        ("5 − 3 − 1", "5 - 3 - 1"),
        ("6 × 4 ÷ 2", "6(4/2)"),
        ("(1, -2)", "(1, -2)"),
        ("{1, 2, 3}", "{1, 2, 3}"),
        ("2, 3, 5", "2, 3, 5"),
        ("x**2", "x^2"),
        ("sin x", "sin(x)"),
        ("|x - 3|", "abs(x - 3)"),
        ("5!", "5!"),
        ("2πr", "2pi*r"),
    ],
)
def test_round_trips_literal_form(source: str, rendered: str) -> None:
    assert render_text(parse_text(source)) == rendered
    # The rendered text is itself in the grammar.
    assert render_text(parse_text(rendered)) == rendered


def test_fraction_stays_unreduced() -> None:
    value = parse_text("4/6")
    assert isinstance(value, ExprValue)
    assert literal_fraction(value.expr) == (4, 6)


def test_mixed_number_is_whole_plus_fraction_not_product() -> None:
    value = parse_text("3 1/2")
    assert isinstance(value, ExprValue)
    assert sympy.simplify(value.expr.doit() - sympy.Rational(7, 2)) == 0


def test_relation_and_sequence_shapes() -> None:
    assert isinstance(parse_text("x = 2"), RelationValue)
    seq = parse_text("(1, 2)")
    assert isinstance(seq, SequenceValue) and seq.bracket == "paren"
    assert isinstance(parse_text("(x + 1)"), ExprValue)


def test_symbols_are_shared_real_symbols() -> None:
    a = parse_text("x")
    b = parse_text("x + 0")
    assert isinstance(a, ExprValue) and isinstance(b, ExprValue)
    assert a.expr in b.expr.free_symbols
    assert a.expr.is_real


@pytest.mark.parametrize(
    "bad",
    ["", "2 +", "x = = 2", "1 < x < 3", "2 3", "x / 0", "(1, 2", "@", "x $ 2"],
)
def test_rejects_off_grammar_text(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_text(bad)


@pytest.mark.parametrize("huge", ["9^9^9^9", "2^5000", "1" * 40, "+".join(["x"] * 500)])
def test_size_limits_fail_closed(huge: str) -> None:
    with pytest.raises(MathInputTooLargeError):
        parse_text(huge)
