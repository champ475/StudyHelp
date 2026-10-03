import pytest

from studyhelp.mathexpr import from_mathjson, parse_text, render_text
from studyhelp.mathexpr.to_mathjson import to_mathjson


@pytest.mark.parametrize(
    "text",
    [
        "2x + 3 = 7",
        "x = 7/2",
        "4/6",
        "3 1/2",
        "-x^2 + 3x - 5",
        "2(x + 1)",
        "sqrt(8)",
        "(1, -2)",
        "{1, 2, 3}",
        "2, 3, 5",
        "2.5",
        "-3.25",
        "x <= 4",
        "sin(x)^2 + cos(x)^2",
        "5!",
        "2pi*r",
        "abs(x - 3)",
    ],
)
def test_round_trip(text: str) -> None:
    value = parse_text(text)
    assert render_text(from_mathjson(to_mathjson(value))) == render_text(value)
