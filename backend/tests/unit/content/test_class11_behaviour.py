"""Class 11 behaviours (ARCHITECTURE.md D105): the typed `i` is the
imaginary unit, answers in a + bi form, radians never accepted as a degree
count, inequalities solved with the sign flipped, derivatives checked by
value."""

from typing import Any

from studyhelp.content.builders import node, problem
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification.engine import EngineVerifier

COMPLEX = problem(
    "c11-test-complex",
    [node("s1", "expression", "5 + i", [], ["complex_standard"])],
    {"expr": "5 + i"},
    start="(2 + 3i)*(1 - i)",
    student_class=11,
    topic="c11.complex_numbers",
)
RADIANS = problem(
    "c11-test-radians",
    [node("s1", "expression", "pi/10", [], ["simplest_exact"])],
    {"expr": "pi/10"},
    student_class=11,
    topic="c11.trigonometric_functions",
)
INEQUALITY = problem(
    "c11-test-inequality",
    [node("s1", "inequality", "x > -3", [], ["solved_for:x"])],
    {"expr": "x > -3"},
    start="-2x < 6",
    student_class=11,
    topic="c11.linear_inequalities",
)
DERIVATIVE = problem(
    "c11-test-derivative",
    [node("s1", "expression", "2x*sin(x) + x^2*cos(x)", [], [])],
    {"expr": "2x*sin(x) + x^2*cos(x)"},
    student_class=11,
    topic="c11.limits_derivatives",
)


def _submit(p: Any, mathjson: Any) -> Any:
    return EngineVerifier(p.ncert_ref.topic).verify_step(
        ProblemState(problem=p), StudentStep(step_type="math_line", fields={"mathjson": mathjson})
    )


def test_typed_i_is_the_imaginary_unit() -> None:
    # The editor sends `5+i` as Add(5, "i") and `3i` as InvisibleOperator(3, "i").
    assert _submit(COMPLEX, ["Add", 5, "i"]).matched_step_id == "s1"
    assert not _submit(COMPLEX, ["Add", 5, ["Negate", "i"]]).is_valid
    unexpanded = _submit(
        COMPLEX,
        ["Add", 2, ["InvisibleOperator", 3, "i"], ["Negate", ["InvisibleOperator", 2, "i"]], 3],
    )
    assert unexpanded.is_valid and unexpanded.matched_step_id is None  # true, not yet a + bi


def test_a_degree_count_is_not_a_radian_answer() -> None:
    assert _submit(RADIANS, ["Divide", "Pi", 10]).matched_step_id == "s1"
    assert _submit(RADIANS, ["Degrees", 18]).matched_step_id is None


def test_inequality_must_be_flipped() -> None:
    assert _submit(INEQUALITY, ["Greater", "x", ["Negate", 3]]).matched_step_id == "s1"
    assert not _submit(INEQUALITY, ["Less", "x", ["Negate", 3]]).is_valid


def test_derivative_is_checked_by_value_not_notation() -> None:
    ok = [
        "Add",
        ["Multiply", "x", 2, ["Sin", "x"]],
        ["Multiply", ["Power", "x", 2], ["Cos", "x"]],
    ]
    assert _submit(DERIVATIVE, ok).matched_step_id == "s1"
    wrong = ["Multiply", 2, "x", ["Cos", "x"]]  # product of the derivatives
    assert not _submit(DERIVATIVE, wrong).is_valid
