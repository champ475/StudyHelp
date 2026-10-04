"""Structured two-column proofs (ARCHITECTURE.md D102): each student line
is a *statement* (typed in the math editor) plus a *reason* chosen from
the problem's closed list (`given["reasons"]`). Verified deterministically
— the LLM never judges a proof step (D1).

A proof problem's step graph is a dependency graph: a node's statement
needs every node that points at it (its premises) to be established
first. Independent premises can come in any order, so the frontier is
"every unproved statement whose premises are all proved" rather than the
procedural DAG's next hop.

A line is

1. **a proof step** — the same claim as an available node
   (`geometry.statements_equivalent`: naming and order don't matter) with
   one of that node's accepted reasons → accepted;
2. **a wrong reason** — right statement, reason not accepted for it →
   rejected (`proof:wrong_reason`);
3. **ahead of its premises** — the statement of a node whose premises
   aren't proved yet → rejected (`proof:premise_missing`): stating the
   conclusion first is the gap a teacher marks;
4. **a wrong correspondence** — the right two triangles matched vertex to
   vertex wrongly (`△ABC ≅ △ACD` for `△ABC ≅ △CDA`) → rejected
   (`proof:correspondence`);
5. **a restated given** → accepted, nothing advances;
6. **anything else** → passed through (D2): without a full fact base the
   verifier can't tell a true-but-unplanned statement from a false one,
   and it never tells a child a possibly-true line is wrong.
"""

from __future__ import annotations

from studyhelp.mathexpr.geometry import (
    same_triangles_other_correspondence,
    statements_equivalent,
)
from studyhelp.mathexpr.render import render_text
from studyhelp.mathexpr.text_parser import parse_text
from studyhelp.mathexpr.values import MathValue
from studyhelp.schemas.step_schema import Problem, StepNode
from studyhelp.schemas.verify import (
    ErrorSignal,
    FieldDiscrepancy,
    ProblemState,
    StudentStep,
    VerifyResult,
)
from studyhelp.verification.confidence import UNDECIDED_PASSTHROUGH_CONFIDENCE
from studyhelp.verification.engine.matching import expected_value
from studyhelp.verification.engine.student_input import parse_student_value, structured_fields

GIVEN_REASON = "Given"


def is_proof_problem(problem: Problem) -> bool:
    return any(n.check is not None and n.check.kind == "proof_step" for n in problem.step_graph)


def premises_of(problem: Problem, step_id: str) -> set[str]:
    return {n.step_id for n in problem.step_graph if step_id in n.next}


def available_step_ids(problem: Problem, accepted_step_ids: list[str]) -> set[str]:
    accepted = set(accepted_step_ids)
    return {
        n.step_id
        for n in problem.step_graph
        if n.step_id not in accepted and premises_of(problem, n.step_id) <= accepted
    }


def _normalize(text: str) -> str:
    return " ".join(text.strip().lower().split())


def given_facts(problem: Problem) -> list[MathValue]:
    facts: list[MathValue] = []
    for text in problem.given.get("facts", []):
        try:
            facts.append(parse_text(str(text)))
        except ValueError:
            continue
    return facts


def _reject(
    note: str, node: StepNode, field: str, expected: object, actual: object
) -> VerifyResult:
    return VerifyResult(
        is_valid=False,
        matched_step_id=None,
        confidence=1.0,
        field_agreement=0.0,
        error_signal=ErrorSignal(
            kind="field_mismatch",
            discrepant_fields=[FieldDiscrepancy(field=field, expected=expected, actual=actual)],
            nearest_matched_step_id=node.step_id,
            note=note,
        ),
    )


def verify_proof_step(
    problem_state: ProblemState,
    student_step: StudentStep,
    *,
    allowed_heads: frozenset[str],
) -> VerifyResult:
    problem = problem_state.problem
    allowed_reasons = {_normalize(str(r)): str(r) for r in problem.given.get("reasons", [])}
    reason_raw = student_step.fields.get("reason")
    if not isinstance(reason_raw, str) or _normalize(reason_raw) not in allowed_reasons:
        return VerifyResult(
            is_valid=False,
            matched_step_id=None,
            confidence=1.0,
            error_signal=ErrorSignal(kind="malformed", note="choose a reason from the list"),
        )
    reason = allowed_reasons[_normalize(reason_raw)]
    try:
        value = parse_student_value(
            student_step.fields, allowed_heads=allowed_heads, text_allowed=False
        )
    except ValueError as exc:
        return VerifyResult(
            is_valid=False,
            matched_step_id=None,
            confidence=1.0,
            error_signal=ErrorSignal(kind="malformed", note=str(exc)),
        )
    fields = {**structured_fields(value), "reason": reason}

    accepted = set(problem_state.accepted_step_ids)
    open_nodes = [
        n
        for n in problem.step_graph
        if n.step_id not in accepted and n.check is not None and n.check.kind == "proof_step"
    ]
    same = [n for n in open_nodes if statements_equivalent(value, expected_value(n))]
    available = available_step_ids(problem, problem_state.accepted_step_ids)

    if same:
        node = next((n for n in same if n.step_id in available), same[0])
        if node.step_id not in available:
            result = _reject(
                "proof:premise_missing",
                node,
                "premises",
                "the statements this one depends on",
                fields["expr"],
            )
            return result.model_copy(update={"parsed_fields": fields})
        assert node.check is not None
        accepted_reasons = {_normalize(r) for r in (node.check.reasons or [])}
        if _normalize(reason) not in accepted_reasons:
            result = _reject(
                "proof:wrong_reason",
                node,
                "reason",
                node.expected_state.get("reason"),
                reason,
            )
            return result.model_copy(update={"parsed_fields": fields})
        return VerifyResult(
            is_valid=True, matched_step_id=node.step_id, confidence=1.0, parsed_fields=fields
        )

    for node in open_nodes:
        if same_triangles_other_correspondence(value, expected_value(node)):
            result = _reject(
                "proof:correspondence",
                node,
                "expr",
                render_text(expected_value(node)),
                fields["expr"],
            )
            return result.model_copy(update={"parsed_fields": fields})

    if any(statements_equivalent(value, fact) for fact in given_facts(problem)):
        return VerifyResult(
            is_valid=True,
            matched_step_id=None,
            confidence=1.0,
            error_signal=ErrorSignal(kind="none", note="restated_given"),
            parsed_fields=fields,
        )
    return VerifyResult(
        is_valid=True,
        matched_step_id=None,
        confidence=UNDECIDED_PASSTHROUGH_CONFIDENCE,
        error_signal=ErrorSignal(kind="none", note="proof:unrecognised_statement"),
        parsed_fields=fields,
    )
