"""Class 8 behaviours the generic walkthrough can't see (ARCHITECTURE.md
D101): the positive domain on lengths, percentages as the editor sends
them, the single-power answer form, and the walkthrough's skip-ahead."""

from typing import Any

from studyhelp.content.builders import node, problem
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification.engine import EngineVerifier

_HYPOTENUSE = problem(
    "c08-test-pythagoras",
    [
        node("s1", "equation", "c^2 = 25", ["s2"], domain="positive"),
        node("s2", "equation", "c = 5", [], ["solved_for:c", "integer"], domain="positive"),
    ],
    {"expr": "c = 5"},
    start="c^2 = 3^2 + 4^2",
    student_class=8,
    topic="c08.pythagoras",
)

_PERCENT = problem(
    "c08-test-percent",
    [node("s1", "numeric_value", "1/4", [])],
    {"expr": "1/4"},
    student_class=8,
    topic="c08.percentages",
)

_POWER = problem(
    "c08-test-power",
    [node("s1", "expression", "2^11", [], ["single_power"])],
    {"expr": "2^11"},
    start="2^5 * 2^6",
    student_class=8,
    topic="c08.exponents",
)


def _submit(p: Any, mathjson: Any, accepted: list[str] | None = None) -> Any:
    verifier = EngineVerifier(p.ncert_ref.topic)
    return verifier.verify_step(
        ProblemState(problem=p, accepted_step_ids=accepted or []),
        StudentStep(step_type="math_line", fields={"mathjson": mathjson}),
    )


def test_hypotenuse_square_root_step_is_valid_for_a_length() -> None:
    result = _submit(_HYPOTENUSE, ["Equal", "c", 5], ["s1"])
    assert result.is_valid and result.matched_step_id == "s2"


def test_negative_root_is_rejected_for_a_length() -> None:
    result = _submit(_HYPOTENUSE, ["Equal", "c", -5], ["s1"])
    assert not result.is_valid


def test_skipping_straight_to_the_length_is_accepted() -> None:
    result = _submit(_HYPOTENUSE, ["Equal", "c", 5])
    assert result.is_valid and result.matched_step_id == "s2"


def test_percent_typed_in_the_editor_is_accepted() -> None:
    # MathLive's Compute Engine sends `25\%` as 0.25 (pinned in the contract fixture).
    assert _submit(_PERCENT, 0.25).is_valid
    assert not _submit(_PERCENT, 25).is_valid


def test_power_answer_must_be_a_single_power() -> None:
    assert _submit(_POWER, ["Power", 2, 11]).is_valid
    # The value is a true line (an accepted intermediate), but it doesn't
    # finish the problem: the answer must be written as one power.
    value = _submit(_POWER, 2048)
    assert value.matched_step_id is None
    wrong = _submit(_POWER, ["Power", 2, 30])
    assert not wrong.is_valid
