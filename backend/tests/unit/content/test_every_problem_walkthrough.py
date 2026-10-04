"""Every engine problem in the fixtures, every class (ARCHITECTURE.md D99):
solving it with the authored milestones — submitted exactly as the
MathLive editor would — is accepted step by step and finishes it; a
perturbed answer at the first step is never accepted; every step type and
misconception is wired. This is the per-class regression net: a bad
generator, form constraint or converter change fails here, not in a
classroom."""

import json
from functools import cache
from pathlib import Path

import pytest

from studyhelp.mathexpr import (
    ExprValue,
    RelationValue,
    SequenceValue,
    TextValue,
    parse_text,
    render_text,
)
from studyhelp.mathexpr import builders as b
from studyhelp.mathexpr.to_mathjson import to_mathjson
from studyhelp.mathexpr.values import MathValue
from studyhelp.schemas.step_schema import Problem, StepNode
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.seed.loader import load_problems
from studyhelp.verification.engine import EngineVerifier
from studyhelp.verification.engine.matching import expected_value
from studyhelp.verification.engine.validation import is_engine_problem

_FIXTURES = Path(__file__).parents[3] / "src" / "studyhelp" / "seed" / "fixtures"


@cache
def _engine_problems() -> list[Problem]:
    return [p for p in load_problems() if is_engine_problem(p)]


@cache
def _step_types() -> dict[str, set[str]]:
    declared: dict[str, set[str]] = {}
    for path in (_FIXTURES / "step_types").glob("*.json"):
        for row in json.loads(path.read_text(encoding="utf-8")):
            declared.setdefault(row["topic"], set()).add(row["step_type_key"])
    return declared


@cache
def _misconception_topics() -> set[str]:
    topics: set[str] = set()
    for path in (_FIXTURES / "misconception_bank").glob("*.json"):
        for row in json.loads(path.read_text(encoding="utf-8")):
            topics.add(row["topic"])
    return topics


def _submission(node: StepNode, value: MathValue, reason: str | None = None) -> StudentStep:
    if node.check is not None and node.check.kind == "proof_step":
        primary = node.expected_state["reason"] if reason is None else reason
        return StudentStep(
            step_type="proof_line", fields={"mathjson": to_mathjson(value), "reason": primary}
        )
    if isinstance(value, TextValue):
        return StudentStep(step_type="text", fields={"text": value.text})
    return StudentStep(step_type="math_line", fields={"mathjson": to_mathjson(value)})


def _perturb(value: MathValue) -> MathValue:
    one = b.number(1)
    if isinstance(value, ExprValue):
        return ExprValue(b.add(value.expr, one))
    if isinstance(value, RelationValue):
        return RelationValue(value.lhs, value.op, b.add(value.rhs, one))
    if isinstance(value, SequenceValue):
        first, *rest = value.items
        return SequenceValue(items=(_perturb(first), *rest), bracket=value.bracket)
    return TextValue(value.text + " not")


def _is_proof(problem: Problem) -> bool:
    return any(n.check is not None and n.check.kind == "proof_step" for n in problem.step_graph)


def _main_path(problem: Problem) -> list[StepNode]:
    if _is_proof(problem):
        # A proof's dependency graph is authored in a valid proving order.
        return list(problem.step_graph)
    path: list[StepNode] = []
    current = problem.step_graph[0]
    while True:
        path.append(current)
        if not current.next:
            return path
        nxt = problem.node(current.next[0])
        assert nxt is not None
        current = nxt


def _ids() -> list[str]:
    return [p.problem_id for p in _engine_problems()]


@pytest.mark.parametrize("problem_id", _ids())
def test_authored_solution_walks_to_the_end(problem_id: str) -> None:
    problem = next(p for p in _engine_problems() if p.problem_id == problem_id)
    verifier = EngineVerifier(problem.ncert_ref.topic)
    accepted: list[str] = []
    previous: dict[str, object] | None = None
    for node in _main_path(problem):
        value = expected_value(node)
        step = _submission(node, value)
        result = verifier.verify_step(
            ProblemState(problem=problem, accepted_step_ids=accepted, previous_line=previous), step
        )
        assert result.is_valid, (node.step_id, render_text(value), result.error_signal)
        assert result.matched_step_id == node.step_id, (node.step_id, result.matched_step_id)
        accepted.append(node.step_id)
        if "mathjson" in step.fields:
            previous = step.fields
    assert not problem.node(accepted[-1]).next  # type: ignore[union-attr]


@pytest.mark.parametrize("problem_id", _ids())
def test_a_wrong_first_step_is_never_accepted_as_that_step(problem_id: str) -> None:
    problem = next(p for p in _engine_problems() if p.problem_id == problem_id)
    first = problem.step_graph[0]
    if _is_proof(problem):
        # The right statement with a reason that isn't accepted for it.
        assert first.check is not None
        accepted = {r.lower() for r in first.check.reasons or []}
        wrong_reason = next(r for r in problem.given["reasons"] if str(r).lower() not in accepted)
        result = EngineVerifier(problem.ncert_ref.topic).verify_step(
            ProblemState(problem=problem), _submission(first, expected_value(first), wrong_reason)
        )
        assert result.matched_step_id != first.step_id
        return
    value = expected_value(first)
    if first.check is not None and first.check.kind == "antiderivative":
        # F + 1 + C is still an antiderivative; 2F isn't (D106).
        two = b.number(2)
        wrong: MathValue = (
            RelationValue(value.lhs, value.op, b.mul(two, value.rhs))
            if isinstance(value, RelationValue)
            else ExprValue(b.mul(two, value.expr))  # type: ignore[union-attr]
        )
    else:
        wrong = _perturb(value)
    result = EngineVerifier(problem.ncert_ref.topic).verify_step(
        ProblemState(problem=problem), _submission(first, wrong)
    )
    assert result.matched_step_id != first.step_id


@pytest.mark.parametrize("problem_id", _ids())
def test_wiring(problem_id: str) -> None:
    problem = next(p for p in _engine_problems() if p.problem_id == problem_id)
    topic = problem.ncert_ref.topic
    declared = _step_types().get(topic, set())
    for node in problem.step_graph:
        assert node.type in declared, (topic, node.type)
    assert topic in _misconception_topics(), f"{topic} has no misconception-bank entries"
    # The final answer must parse in the authoring grammar (leakage/LLM use).
    final = problem.final_answer
    if isinstance(final, dict) and "expr" in final:
        parse_text(str(final["expr"]))
