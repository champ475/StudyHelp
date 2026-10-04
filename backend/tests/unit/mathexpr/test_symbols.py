"""Greek letters, trig/inverse-trig forms, degrees and named angles
(ARCHITECTURE.md D97): every one reads the same whether it arrives as a
Unicode glyph, a name, LaTeX (LLM drafts) or MathLive's MathJSON — and the
Compute Engine quirks that turn γ/φ/ζ into named constants are undone."""

import pytest
import sympy

from studyhelp.dialogue.math_leakage import ProtectedMath, contains_math_leakage, latex_to_text
from studyhelp.mathexpr import (
    ExprValue,
    from_mathjson,
    parse_text,
    render_latex,
    render_text,
    values_equivalent,
)
from studyhelp.mathexpr.symbols import CE_ALIASES, GREEK_NAMES, LATEX_COMMAND, UNICODE_TO_NAME
from studyhelp.mathexpr.to_mathjson import to_mathjson
from studyhelp.mathexpr.values import symbol


@pytest.mark.parametrize("name", sorted(GREEK_NAMES))
def test_every_greek_letter_round_trips_every_way(name: str) -> None:
    value = parse_text(name)
    assert isinstance(value, ExprValue) and value.expr == symbol(name)
    assert render_text(value) == name
    assert render_latex(value) == LATEX_COMMAND[name]
    assert from_mathjson(to_mathjson(value)) == value
    assert from_mathjson(name) == value


@pytest.mark.parametrize(("glyph", "name"), sorted(UNICODE_TO_NAME.items()))
def test_unicode_glyphs(glyph: str, name: str) -> None:
    value = parse_text(f"2{glyph}")
    assert isinstance(value, ExprValue)
    assert symbol(name) in value.expr.free_symbols


@pytest.mark.parametrize(("ce_name", "letter"), sorted(CE_ALIASES.items()))
def test_compute_engine_constants_are_letters_again(ce_name: str, letter: str) -> None:
    value = from_mathjson(ce_name)
    assert isinstance(value, ExprValue) and value.expr == symbol(letter)


def test_case_matters_for_greek() -> None:
    lower, upper = parse_text("delta"), parse_text("Delta")
    assert isinstance(lower, ExprValue) and isinstance(upper, ExprValue)
    assert lower.expr != upper.expr


def test_pi_stays_the_constant_and_capital_pi_is_a_letter() -> None:
    assert from_mathjson("Pi") == ExprValue(sympy.pi)
    capital = from_mathjson("CapitalPi")
    assert isinstance(capital, ExprValue) and capital.expr.is_Symbol


@pytest.mark.parametrize(
    ("text", "rendered", "latex"),
    [
        ("sin(30°)", "sin(30°)", r"\sin\left(30^{\circ}\right)"),
        ("sin^-1 x", "arcsin(x)", r"\sin^{-1}\left(x\right)"),
        ("tan⁻¹(1)", "arctan(1)", r"\tan^{-1}\left(1\right)"),
        ("cosec θ", "cosec(theta)", r"\operatorname{cosec}\left(\theta\right)"),
        ("csc θ", "cosec(theta)", r"\operatorname{cosec}\left(\theta\right)"),
        ("sin^2 θ + cos^2 θ", "sin(theta)^2 + cos(theta)^2", None),
        ("α + β = 90°", "alpha + beta = 90°", r"\alpha + \beta = 90^{\circ}"),
        ("∠ABC = 60°", "∠ABC = 60°", r"\angle ABC = 60^{\circ}"),
        ("binomial(5, 2)", "binomial(5, 2)", r"\binom{5}{2}"),
    ],
)
def test_trig_degrees_angles_render_and_round_trip(
    text: str, rendered: str, latex: str | None
) -> None:
    value = parse_text(text)
    assert render_text(value) == rendered
    assert render_text(parse_text(rendered)) == rendered
    if latex is not None:
        assert render_latex(value) == latex
    assert render_text(from_mathjson(to_mathjson(value))) == rendered


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("sin(30°)", "1/2"),
        ("cos(60°)", "1/2"),
        ("tan(45°)", "1"),
        ("sin^2 θ + cos^2 θ", "1"),
        ("1 + tan^2 θ", "sec^2 θ"),
        ("arctan(1)", "pi/4"),
        ("90°", "pi/2"),
        ("binomial(5, 2)", "10"),
        ("∠CBA", "∠ABC"),
    ],
)
def test_equivalences(a: str, b: str) -> None:
    assert values_equivalent(parse_text(a), parse_text(b)).equivalent


def test_inverse_trig_from_the_editor() -> None:
    value = from_mathjson(["Apply", ["InverseFunction", "Sin"], "x"])
    assert render_text(value) == "arcsin(x)"
    with pytest.raises(ValueError):
        from_mathjson(["Apply", ["InverseFunction", "Ln"], "x"])


def test_named_angle_validation() -> None:
    with pytest.raises(ValueError):
        from_mathjson(["Angle", "x"])
    with pytest.raises(ValueError):
        from_mathjson(["Angle", "A", "B", "C", "D"])


def test_angle_answers_are_protected_in_every_notation() -> None:
    protected = [ProtectedMath.from_text("θ = 45°", ["solved_for:theta"])]
    assert contains_math_leakage("So θ = 45° here.", protected)
    assert contains_math_leakage(r"So $\theta = 45^{\circ}$ here.", protected)
    assert contains_math_leakage("The angle is 45 degrees.", protected)
    assert not contains_math_leakage("Look at the right angle, 90°.", protected)
    angle = [ProtectedMath.from_text("∠ABC = 60°")]
    assert contains_math_leakage(r"so $\angle ABC = 60^\circ$", angle)


def test_latex_conversion_of_ncert_notation() -> None:
    converted = latex_to_text(r"\sin^{-1}x + \operatorname{cosec}\theta + 30^{\circ}")
    assert render_text(parse_text(converted)) == "arcsin(x) + cosec(theta) + 30°"


def test_band_whitelists() -> None:
    from studyhelp.mathexpr.mathjson import ALGEBRA_HEADS, SECONDARY_HEADS

    # Angles in degrees are Class 6+; trig is Class 9+; inverse trig 11+.
    assert render_text(from_mathjson(["Degrees", 30], allowed_heads=ALGEBRA_HEADS)) == "30°"
    with pytest.raises(ValueError):
        from_mathjson(["Sin", "x"], allowed_heads=ALGEBRA_HEADS)
    with pytest.raises(ValueError):
        from_mathjson(["Arcsin", "x"], allowed_heads=SECONDARY_HEADS)
