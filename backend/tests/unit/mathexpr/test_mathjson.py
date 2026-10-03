import pytest

from studyhelp.mathexpr import (
    ExprValue,
    RelationValue,
    SequenceValue,
    TextValue,
    from_mathjson,
    render_text,
)
from studyhelp.mathexpr.forms import literal_fraction
from studyhelp.mathexpr.mathjson import ARITHMETIC_HEADS


@pytest.mark.parametrize(
    ("node", "rendered"),
    [
        (["Equal", ["Add", ["InvisibleOperator", 2, "x"], 3], 7], "2x + 3 = 7"),
        (["Divide", 4, 6], "4/6"),
        (["Rational", 4, 6], "4/6"),
        (["InvisibleOperator", 3, ["Divide", 1, 2]], "3 + 1/2"),
        (["Subtract", ["Multiply", 3, "x"], "x"], "3x - x"),
        (["Negate", 3], "-3"),
        (["Power", "x", 2], "x^2"),
        (["Square", ["Delimiter", ["Add", "x", 1]]], "(x + 1)^2"),
        (["Sqrt", 8], "sqrt(8)"),
        (["LessEqual", "x", 4], "x <= 4"),
        (["Multiply", 2, "Pi", "r"], "2pi*r"),
        ({"num": "3.50"}, "3.5"),
        (3.25, "3.25"),
        (["Add", ["Add", 1, 2], 3], "1 + 2 + 3"),
        (["Delimiter", ["Sequence", 1, ["Negate", 2]]], "(1, -2)"),
        (["Set", 1, 2], "{1, 2}"),
        (["Sequence", 2, 3, 5], "2, 3, 5"),
        ({"fn": ["Add", {"sym": "x"}, 1]}, "x + 1"),
    ],
)
def test_converts_non_canonical_mathjson(node: object, rendered: str) -> None:
    assert render_text(from_mathjson(node)) == rendered


def test_literal_fraction_preserved_for_form_checks() -> None:
    value = from_mathjson(["Divide", 4, 6])
    assert isinstance(value, ExprValue)
    assert literal_fraction(value.expr) == (4, 6)


def test_shapes() -> None:
    assert isinstance(from_mathjson(["Equal", "x", 2]), RelationValue)
    assert isinstance(from_mathjson(["Tuple", 1, 2]), SequenceValue)
    assert isinstance(from_mathjson("'acute'"), TextValue)
    assert isinstance(from_mathjson({"str": "yes"}), TextValue)


@pytest.mark.parametrize(
    "bad",
    [
        ["Error", "'missing'"],
        ["Foo", 1],
        ["Divide", 1, 0],
        ["Equal", 1, 2, 3],
        ["Power", 2, 5000],
        ["Power", 9, ["Power", 9, 9]],
        True,
        ["Add"],
        "not an identifier!",
        {"weird": 1},
        ["Add", "'text'", 1],
    ],
)
def test_fails_closed(bad: object) -> None:
    with pytest.raises(ValueError):
        from_mathjson(bad)


def test_band_whitelist_blocks_heads_above_level() -> None:
    with pytest.raises(ValueError):
        from_mathjson(["Sin", "x"], allowed_heads=ARITHMETIC_HEADS)
    with pytest.raises(ValueError):
        from_mathjson(["Power", "x", 2], allowed_heads=ARITHMETIC_HEADS)
    assert render_text(from_mathjson(["Add", 1, 2], allowed_heads=ARITHMETIC_HEADS)) == "1 + 2"


def test_deep_nesting_fails_closed() -> None:
    node: object = 1
    for _ in range(2000):
        node = ["Negate", node]
    with pytest.raises(ValueError):
        from_mathjson(node)
