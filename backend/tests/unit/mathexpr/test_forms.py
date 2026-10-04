import pytest

from studyhelp.mathexpr import from_mathjson, parse_text, satisfies
from studyhelp.mathexpr.forms import failed_forms, parse_form


@pytest.mark.parametrize(
    ("text", "form", "expected"),
    [
        ("2^11", "single_power", True),
        ("a^-3", "single_power", True),
        ("2048", "single_power", False),
        ("2^5 * 2^6", "single_power", False),
        ("(2^3)^4", "single_power", False),
        ("4/6", "reduced_fraction", False),
        ("2/3", "reduced_fraction", True),
        ("-2/3", "reduced_fraction", True),
        ("5", "reduced_fraction", True),
        ("6/3", "reduced_fraction", False),
        ("x = 14/4", "reduced_fraction", False),
        ("x = 7/2", "reduced_fraction", True),
        ("x = 7/2", "solved_for:x", True),
        ("7/2 = x", "solved_for:x", True),
        ("2x = 7", "solved_for:x", False),
        ("x = x/2 + 1", "solved_for:x", False),
        ("2(x+3)", "expanded", False),
        ("2x + 6", "expanded", True),
        ("(x+1)^2", "expanded", False),
        ("3x - x", "collected", False),
        ("2x + 6", "collected", True),
        ("2x + 3 + 4", "collected", False),
        ("2x + 6", "simplified", True),
        ("2x + 6/4", "simplified", False),
        ("2(x+3)", "factored", True),
        ("(x+1)(x-2)", "factored", True),
        ("x^2 - x - 2", "factored", False),
        ("3.5", "decimal", True),
        ("7/2", "decimal", False),
        ("12", "integer", True),
        ("-12", "integer", True),
        ("12/1", "integer", False),
    ],
)
def test_forms(text: str, form: str, expected: bool) -> None:
    assert satisfies(parse_text(text), form) is expected


def test_forms_hold_for_mathjson_input_too() -> None:
    assert not satisfies(from_mathjson(["Divide", 4, 6]), "reduced_fraction")
    assert satisfies(from_mathjson(["Divide", 2, 3]), "reduced_fraction")


def test_failed_forms_lists_each_failure() -> None:
    assert failed_forms(parse_text("x = 14/4"), ["solved_for:x", "reduced_fraction"]) == [
        "reduced_fraction"
    ]


def test_unknown_form_is_an_authoring_error() -> None:
    with pytest.raises(ValueError):
        parse_form("tidy")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("49pi", True),
        ("49/2 pi", True),
        ("6sqrt(2)", True),
        ("-3sqrt(5)/2", True),
        ("-1/2", True),
        ("7*7*pi", False),
        ("pi*7^2", False),
        ("sqrt(72)", False),
        ("2sqrt(18)", False),
        ("98/4 pi", False),
    ],
)
def test_simplest_exact(text: str, expected: bool) -> None:
    """Exact answers in simplest form: a reduced number times one π or
    one square-free root (D103)."""
    assert satisfies(parse_text(text), "simplest_exact") is expected
