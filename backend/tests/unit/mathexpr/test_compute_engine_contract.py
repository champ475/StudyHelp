"""The frontend ↔ backend MathJSON contract (ARCHITECTURE.md D96), pinned
against REAL Compute Engine output — `fixtures/compute_engine_0_147_
samples.json` was captured from `ce.parse(latex, {canonical: false}).json`
with the exact library version the frontend ships, not hand-written.

Writing this test against real output is what caught four converter
assumptions that hand-written MathJSON never would have: CE nests
`a + b - c` as `Add(a, Subtract(b, c))`; a bare comma list arrives as a
`Delimiter` with `"','"`; `e^x` uses the plain symbol `e`; and `\\log_2`
is `Lb`. Regenerate the fixture whenever `@cortex-js/compute-engine` is
upgraded."""

import json
from pathlib import Path

import pytest

from studyhelp.mathexpr import (
    SequenceValue,
    from_mathjson,
    parse_text,
    render_text,
    satisfies,
    values_equivalent,
)

_FIXTURES = Path(__file__).parent / "fixtures"
_SAMPLES = json.loads((_FIXTURES / "compute_engine_0_147_samples.json").read_text("utf-8"))[
    "samples"
]
_EXPECTED = json.loads((_FIXTURES / "compute_engine_0_147_expected_text.json").read_text("utf-8"))


@pytest.mark.parametrize("sample", _SAMPLES, ids=[s["latex"] for s in _SAMPLES])
def test_every_real_editor_payload_converts(sample: dict[str, object]) -> None:
    value = from_mathjson(sample["mathjson"])
    rendered = render_text(value)
    assert rendered == _EXPECTED[sample["latex"]]
    # And the render round-trips through the authoring grammar to an
    # equivalent value — the contract the classifier/LLM path relies on.
    reparsed = parse_text(rendered)
    assert values_equivalent(value, reparsed).equivalent


def _by_latex(latex: str) -> object:
    return next(s["mathjson"] for s in _SAMPLES if s["latex"] == latex)


def test_literal_forms_survive_the_real_editor() -> None:
    assert not satisfies(from_mathjson(_by_latex("\\frac{4}{6}")), "reduced_fraction")
    assert satisfies(from_mathjson(_by_latex("-x^2+3x-5")), "collected")
    assert not satisfies(from_mathjson(_by_latex("3x-x")), "collected")
    assert satisfies(from_mathjson(_by_latex("(x+1)(x-2)")), "factored")
    assert satisfies(from_mathjson(_by_latex("x=\\frac{7}{2}")), "solved_for:x")


def test_bracket_styles() -> None:
    bare = from_mathjson(_by_latex("2, 3, 5"))
    tup = from_mathjson(_by_latex("(1,-2)"))
    assert isinstance(bare, SequenceValue) and bare.bracket == "none"
    assert isinstance(tup, SequenceValue) and tup.bracket == "paren"
