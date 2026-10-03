"""Seed-time validation of engine problems (ARCHITECTURE.md D91): a
mathematically unsound or under-specified fixture never reaches the DB."""

import pytest

from studyhelp.content.builders import node, problem
from studyhelp.content.samples import (
    EVALUATE,
    FRACTION_ANSWER,
    LINEAR,
    POINT,
    ROOTS,
    SIMPLIFY,
    WORD,
)
from studyhelp.verification.engine.validation import (
    EngineProblemError,
    is_engine_problem,
    validate_engine_problem,
)


@pytest.mark.parametrize("p", [LINEAR, FRACTION_ANSWER, SIMPLIFY, EVALUATE, POINT, ROOTS, WORD])
def test_valid_fixtures_pass(p) -> None:  # type: ignore[no-untyped-def]
    assert is_engine_problem(p)
    validate_engine_problem(p)


@pytest.mark.parametrize(
    ("nodes", "final", "start", "message"),
    [
        (
            [node("s1", "equation", "x = 3", [])],
            {"expr": "x = 3"},
            "2x + 3 = 7",
            "not a valid transform",
        ),
        (
            [node("s1", "equation", "x = 2", [])],
            {"expr": "x = 5"},
            None,
            "not equivalent to final_answer",
        ),
        (
            [node("s1", "numeric_value", "14/4", [], ["reduced_fraction"])],
            {"expr": "7/2"},
            None,
            "fails its own forms",
        ),
        (
            [node("s1", "expression", "2x + 6", [])],
            {"expr": "2x + 6"},
            "3x + 6 - x",
            "must declare a form constraint",
        ),
        (
            [node("s1", "equation", "x = = 2", [])],
            {"expr": "x = 2"},
            None,
            "unparseable",
        ),
        (
            [node("s1", "equation", "x = 2", ["s9"])],
            {"expr": "x = 2"},
            None,
            "unknown",
        ),
        (
            [node("s1", "choice", "blue", [], choices=["red", "green"])],
            {"answer": "blue"},
            None,
            "not among choices",
        ),
    ],
)
def test_unsound_fixtures_are_rejected(nodes, final, start, message) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(EngineProblemError, match=message):
        validate_engine_problem(problem("bad", nodes, final, start=start))


def test_mixed_problem_with_unchecked_node_is_rejected() -> None:
    bad = problem("bad", [node("s1", "equation", "x = 2", [])], {"expr": "x = 2"})
    bad.step_graph[0].check = None
    bad.step_graph.append(bad.step_graph[0].model_copy(update={"step_id": "s2"}))
    bad.step_graph[1].check = LINEAR.step_graph[0].check
    with pytest.raises(EngineProblemError, match="without a check spec"):
        validate_engine_problem(bad)
