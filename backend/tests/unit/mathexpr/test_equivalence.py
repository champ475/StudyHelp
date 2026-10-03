import pytest

from studyhelp.mathexpr import (
    Verdict,
    parse_text,
    relation_sides_match,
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
