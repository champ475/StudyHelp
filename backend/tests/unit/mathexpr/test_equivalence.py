import pytest

from studyhelp.mathexpr import (
    Verdict,
    parse_text,
    relation_sides_match,
    relations_equivalent,
    values_equivalent,
)
from studyhelp.mathexpr.values import RelationValue


def _verdict(a: str, b: str, *, ordered: bool = True) -> Verdict:
    return values_equivalent(parse_text(a), parse_text(b), ordered=ordered).verdict


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("2(x+1)", "2x+2"),
        ("7/2", "3.5"),
        ("14/4", "7/2"),
        ("3 1/2", "7/2"),
        ("sqrt(8)", "2sqrt(2)"),
        ("sin(x)^2 + cos(x)^2", "1"),
        ("(x+1)^2", "x^2 + 2x + 1"),
        ("(x^2 - 1)/(x - 1)", "x + 1"),
        ("0.1 + 0.2", "0.3"),
        ("2x + 3 = 7", "2x = 4"),
        ("2x + 3 = 7", "x = 2"),
        ("2x + 3 = 7", "4 = 2x"),
        ("-2x < 6", "x > -3"),
        ("2x + 3y = 6", "y = 2 - 2x/3"),
        ("x^2 = 4", "x^2 - 4 = 0"),
        ("{1, 2, 3}", "{3, 2, 1}"),
    ],
)
def test_equivalent(a: str, b: str) -> None:
    assert _verdict(a, b, ordered=False) is Verdict.EQUIVALENT


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("2(x+1)", "2x+1"),
        ("(x+1)^2", "x^2 + 1"),
        ("7/2", "3.4"),
        ("2x + 3 = 7", "x = 3"),
        ("-2x < 6", "x < -3"),
        ("x^2 = 4", "x = 2"),
        ("x <= 4", "x < 4"),
        ("(1, 2)", "(2, 1)"),
        ("2, 3", "2, 3, 5"),
        ("x + 1", "x = 1"),
    ],
)
def test_not_equivalent(a: str, b: str) -> None:
    assert _verdict(a, b) is Verdict.NOT_EQUIVALENT


def test_unordered_set_comparison() -> None:
    assert _verdict("(1, 2)", "(2, 1)", ordered=False) is Verdict.EQUIVALENT


def test_sides_match_distinguishes_milestone_from_intermediate_line() -> None:
    def rel(text: str) -> RelationValue:
        value = parse_text(text)
        assert isinstance(value, RelationValue)
        return value

    assert relation_sides_match(rel("x = 7/2"), rel("x = 3.5"))
    assert relation_sides_match(rel("7/2 = x"), rel("x = 3.5"))
    assert relation_sides_match(rel("4 > x"), rel("x < 4"))
    assert not relation_sides_match(rel("2x = 7"), rel("x = 7/2"))


def test_verdicts_are_reproducible() -> None:
    results = {
        values_equivalent(parse_text("x^3 - x"), parse_text("x(x-1)(x+1)")) for _ in range(5)
    }
    assert len(results) == 1


@pytest.mark.parametrize(
    ("domain", "expected"),
    [
        ("real", Verdict.NOT_EQUIVALENT),
        ("positive", Verdict.EQUIVALENT),
        ("nonnegative", Verdict.EQUIVALENT),
    ],
)
def test_equation_domain_decides_square_roots(domain: str, expected: Verdict) -> None:
    """A length is positive, so c² = 100 → c = 10 is a valid step (D101)."""
    a, b = parse_text("c^2 = 100"), parse_text("c = 10")
    assert isinstance(a, RelationValue) and isinstance(b, RelationValue)
    assert relations_equivalent(a, b, domain=domain).verdict == expected


def test_positive_domain_still_rejects_the_negative_root() -> None:
    a, b = parse_text("c^2 = 100"), parse_text("c = -10")
    assert isinstance(a, RelationValue) and isinstance(b, RelationValue)
    assert relations_equivalent(a, b, domain="positive").verdict == Verdict.NOT_EQUIVALENT


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("2x + 3y = 6", "y = -2/3 x + 2", Verdict.EQUIVALENT),
        ("2x + 3y = 6", "4x + 6y = 12", Verdict.EQUIVALENT),
        ("2x + 3y = 6", "y = 2/3 x + 2", Verdict.NOT_EQUIVALENT),
        ("2x + 3y = 6", "3y = 6 + 2x", Verdict.NOT_EQUIVALENT),
        ("x^2 + y = 6", "y = 6 - x", Verdict.UNDECIDED),
    ],
)
def test_lines_in_two_variables_are_decided(a: str, b: str, expected: Verdict) -> None:
    """Two linear equations are the same line exactly when their
    coefficients are proportional (D103); non-linear stays undecided."""
    x, y = parse_text(a), parse_text(b)
    assert isinstance(x, RelationValue) and isinstance(y, RelationValue)
    assert relations_equivalent(x, y).verdict == expected
