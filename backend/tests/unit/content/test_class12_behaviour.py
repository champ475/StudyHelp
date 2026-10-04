"""Class 12 behaviours (ARCHITECTURE.md D106): matrices from the editor's
matrix template, vectors with î ĵ k̂, antiderivatives checked by their
derivative with + C required, principal values in radians."""

from typing import Any

from studyhelp.content.builders import node, problem
from studyhelp.dialogue.math_leakage import contains_math_leakage
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification.engine import EngineVerifier, protected_math_for_node

MATRIX = problem(
    "c12-test-matrix",
    [node("s1", "tuple", "[[1, 2], [3, 4]]", [])],
    {"expr": "[[1, 2], [3, 4]]"},
    student_class=12,
    topic="c12.matrices",
)
VECTOR = problem(
    "c12-test-vector",
    [node("s1", "expression", "2ihat + 3jhat - khat", [], ["expanded", "collected"])],
    {"expr": "2ihat + 3jhat - khat"},
    student_class=12,
    topic="c12.vectors",
)
INTEGRAL = problem(
    "c12-test-integral",
    [node("s1", "antiderivative", "x^3/3 + C", [])],
    {"expr": "x^3/3 + C"},
    student_class=12,
    topic="c12.integrals",
)


def _submit(p: Any, mathjson: Any) -> Any:
    return EngineVerifier(p.ncert_ref.topic).verify_step(
        ProblemState(problem=p), StudentStep(step_type="math_line", fields={"mathjson": mathjson})
    )


def _hat(letter: str) -> list[str]:
    return ["OverHat", letter]


def test_matrix_from_the_editor_template() -> None:
    template = ["Matrix", ["List", ["List", 1, 2], ["List", 3, 4]], "'[]'"]
    assert _submit(MATRIX, template).matched_step_id == "s1"
    transposed = ["Matrix", ["List", ["List", 1, 3], ["List", 2, 4]]]
    assert not _submit(MATRIX, transposed).is_valid


def test_unit_vectors_from_the_editor() -> None:
    typed = [
        "Add",
        ["InvisibleOperator", 2, _hat("i")],
        ["Subtract", ["InvisibleOperator", 3, _hat("j")], _hat("k")],
    ]
    assert _submit(VECTOR, typed).matched_step_id == "s1"
    reordered = [
        "Add",
        ["InvisibleOperator", 3, _hat("j")],
        ["InvisibleOperator", 2, _hat("i")],
        ["Negate", _hat("k")],
    ]
    assert _submit(VECTOR, reordered).matched_step_id == "s1"
    assert not _submit(VECTOR, ["Add", ["InvisibleOperator", 2, _hat("i")], _hat("k")]).is_valid


def test_antiderivative_needs_the_right_derivative_and_plus_c() -> None:
    cube_third = ["Divide", ["Power", "x", 3], 3]
    assert _submit(INTEGRAL, ["Add", cube_third, "C"]).matched_step_id == "s1"
    shifted = ["Add", ["Divide", ["Add", ["Power", "x", 3], 6], 3], "C"]
    assert _submit(INTEGRAL, shifted).matched_step_id == "s1"  # another antiderivative
    no_c = _submit(INTEGRAL, cube_third)
    assert not no_c.is_valid and no_c.error_signal.note == "form:plus_constant"
    assert not _submit(INTEGRAL, ["Add", ["Multiply", 3, ["Power", "x", 2]], "C"]).is_valid


def test_the_integral_without_c_still_counts_as_leaked() -> None:
    protected = protected_math_for_node(INTEGRAL.node("s1"))
    assert contains_math_leakage("So it's x^3/3, isn't it?", protected)
    assert not contains_math_leakage("Raise the power by one, then divide.", protected)
