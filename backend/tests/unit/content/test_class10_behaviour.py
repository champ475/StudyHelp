"""Class 10 behaviours (ARCHITECTURE.md D104): pairs of linear equations
checked as consequences of the system, quadratic roots as "or" lists and
root sets, partial root lists, heights in simplest exact form."""

from typing import Any

import pytest

from studyhelp.content.builders import fields, node, problem
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification.engine import EngineVerifier

SYSTEM = problem(
    "c10-test-system",
    [
        node("s1", "equation", "x = 2", ["s2"], ["solved_for:x"]),
        node("s2", "tuple", "(2, 3)", []),
    ],
    {"expr": "(2, 3)"},
    start="2x + y = 7, x - y = -1",
    student_class=10,
    topic="c10.linear_pairs",
)

QUADRATIC = problem(
    "c10-test-quadratic",
    [
        node("s1", "equation", "(x - 2)(x - 3) = 0", ["s2"], ["factored"]),
        node("s2", "set", "{2, 3}", [], allow_intermediate=True),
    ],
    {"expr": "{2, 3}"},
    start="x^2 - 5x + 6 = 0",
    student_class=10,
    topic="c10.quadratic_equations",
)


def _submit(p: Any, text: str, accepted: list[str] | None = None) -> Any:
    return EngineVerifier(p.ncert_ref.topic).verify_step(
        ProblemState(problem=p, accepted_step_ids=accepted or []),
        StudentStep(step_type="math_line", fields=fields(text)),
    )


@pytest.mark.parametrize("line", ["3x = 6", "y = 3", "x + y = 5", "2x + y = 7"])
def test_any_line_the_system_implies_is_a_valid_step(line: str) -> None:
    result = _submit(SYSTEM, line)
    assert result.is_valid and result.matched_step_id is None


@pytest.mark.parametrize("line", ["x = 3", "3x = 7", "x + y = 6"])
def test_a_line_the_system_does_not_imply_is_wrong(line: str) -> None:
    assert not _submit(SYSTEM, line).is_valid


def test_the_solution_pair_finishes_in_either_notation() -> None:
    assert _submit(SYSTEM, "(2, 3)", ["s1"]).matched_step_id == "s2"
    assert _submit(SYSTEM, "x = 2, y = 3").matched_step_id == "s2"
    assert not _submit(SYSTEM, "(3, 2)", ["s1"]).is_valid


def test_factorised_or_list_is_a_valid_step() -> None:
    result = _submit(QUADRATIC, "x - 2 = 0, x - 3 = 0", ["s1"])
    assert result.is_valid and result.matched_step_id is None
    assert not _submit(QUADRATIC, "x - 2 = 0, x + 3 = 0", ["s1"]).is_valid


def test_restating_the_quadratic_is_not_the_factorised_milestone() -> None:
    assert _submit(QUADRATIC, "x^2 - 5x + 6 = 0").matched_step_id != "s1"


def test_roots_finish_as_a_list_or_a_set_and_one_root_is_a_true_line() -> None:
    assert _submit(QUADRATIC, "x = 3, x = 2", ["s1"]).matched_step_id == "s2"
    assert _submit(QUADRATIC, "{2, 3}", ["s1"]).matched_step_id == "s2"
    partial = _submit(QUADRATIC, "x = 2", ["s1"])
    assert partial.is_valid and partial.matched_step_id is None
    assert not _submit(QUADRATIC, "x = -2, x = -3", ["s1"]).is_valid
