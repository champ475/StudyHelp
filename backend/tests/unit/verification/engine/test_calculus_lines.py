"""Calculus notation and ± in student lines (ARCHITECTURE.md D108): typed
with the editor's templates, held unevaluated, accepted as a working line
or as a true "∫ … = value" claim, never as the bare answer itself."""

from typing import Any

import pytest
import sympy

from studyhelp.content.builders import node, problem
from studyhelp.mathexpr.calculus import CalculusTimeoutError, evaluate
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification.engine import EngineVerifier

X2 = ["Power", "x", 2]
DEFINITE = problem(
    "c12-test-definite",
    [node("s1", "numeric_value", "1/3", [])],
    {"expr": "1/3"},
    student_class=12,
    topic="c12.integrals",
)
LIMIT = problem(
    "c11-test-limit",
    [node("s1", "numeric_value", "4", [])],
    {"expr": "4"},
    student_class=11,
    topic="c11.limits_derivatives",
)
INDEFINITE = problem(
    "c12-test-indefinite",
    [node("s1", "antiderivative", "x^3/3 + C", [])],
    {"expr": "x^3/3 + C"},
    student_class=12,
    topic="c12.integrals",
)
DERIVATIVE = problem(
    "c11-test-derivative",
    [node("s1", "expression", "3x^2", [], [])],
    {"expr": "3x^2"},
    student_class=11,
    topic="c11.limits_derivatives",
)
QUADRATIC = problem(
    "c10-test-formula",
    [node("s1", "set", "{(5 + sqrt(13))/2, (5 - sqrt(13))/2}", [])],
    {"expr": "{(5 + sqrt(13))/2, (5 - sqrt(13))/2}"},
    student_class=10,
    topic="c10.quadratic_equations",
)
INTEGRAL = ["Integrate", X2, ["Tuple", "x", 0, 1]]
LIMIT_EXPR = ["Limit", ["Function", ["Divide", ["Subtract", X2, 4], ["Subtract", "x", 2]], "x"], 2]


def _submit(p: Any, mathjson: Any) -> Any:
    return EngineVerifier(p.ncert_ref.topic).verify_step(
        ProblemState(problem=p), StudentStep(step_type="math_line", fields={"mathjson": mathjson})
    )


def test_a_true_integral_statement_gives_its_value() -> None:
    assert _submit(DEFINITE, ["Equal", INTEGRAL, ["Divide", 1, 3]]).matched_step_id == "s1"


def test_a_false_integral_statement_is_wrong() -> None:
    assert not _submit(DEFINITE, ["Equal", INTEGRAL, ["Divide", 1, 2]]).is_valid


def test_the_restated_integral_is_not_the_answer() -> None:
    result = _submit(DEFINITE, INTEGRAL)
    assert result.matched_step_id is None  # equal in value, but not a number yet


def test_limit_statement() -> None:
    assert _submit(LIMIT, ["Equal", LIMIT_EXPR, 4]).matched_step_id == "s1"
    assert not _submit(LIMIT, ["Equal", LIMIT_EXPR, 2]).is_valid


def test_indefinite_integral_written_with_its_sign() -> None:
    line = ["Equal", ["Integrate", X2, "x"], ["Add", ["Divide", ["Power", "x", 3], 3], "C"]]
    assert _submit(INDEFINITE, line).matched_step_id == "s1"


def test_derivative_statement() -> None:
    line = ["Equal", ["D", ["Delimiter", ["Power", "x", 3]], "x"], ["Multiply", 3, X2]]
    assert _submit(DERIVATIVE, line).matched_step_id == "s1"


def test_plus_minus_gives_both_roots() -> None:
    line = ["Equal", "x", ["Divide", ["Measurement", 5, ["Sqrt", 13]], 2]]
    assert _submit(QUADRATIC, line).matched_step_id == "s1"
    wrong = ["Equal", "x", ["Divide", ["Measurement", 5, ["Sqrt", 12]], 2]]
    assert not _submit(QUADRATIC, wrong).is_valid


def test_two_plus_minus_signs_are_rejected_cleanly() -> None:
    line = ["Add", ["Measurement", 1, 2], ["Measurement", 3, 4]]
    assert _submit(QUADRATIC, line).error_signal.kind == "malformed"


def test_slow_calculus_times_out_instead_of_hanging() -> None:
    x = sympy.Symbol("x", real=True)
    with pytest.raises(CalculusTimeoutError):
        evaluate(sympy.Integral(sympy.exp(x**2) * sympy.sin(x) ** 7, x), timeout=0.01)
