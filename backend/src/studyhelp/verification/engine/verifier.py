"""The generic, grade-agnostic step verifier for Classes 6–12
(ARCHITECTURE.md D91). One class serves every engine topic: a problem
declares *what* each milestone is (`StepNode.check`) and this module
decides, with `mathexpr`'s three-valued equivalence, whether a student's
line is

1. **a milestone** — equivalent to a reachable node *and* in that node's
   required form (relations: side-for-side). Frontier match → clean
   accept; further along → accepted at `NON_ADJACENT_MATCH_CONFIDENCE`
   (D11/D59 skip-ahead, for free);
2. **a valid intermediate line** — no milestone matches, but the line is a
   correct transform of the student's previous accepted line (same value
   for expressions, same solution set for equations/inequalities). Accepted
   without advancing `accepted_step_ids` — this is what lets a student
   write steps nobody authored, which the literal-DAG design (D11) never
   could at algebra scale;
3. **undecided** — the maths can't be settled (solver gave up, domain
   problems) → passed through, never rejected (D2's false-negative bias);
4. **wrong** — decisively not equivalent to any reachable milestone and
   not a valid transform → rejected, diagnosed against the frontier node.

Like every verifier, it is called directly by application code as a hard
gate, never by the LLM (D1), and re-runs on every retry (D15).
"""

from __future__ import annotations

from studyhelp.curriculum.profiles import profile_for_class
from studyhelp.mathexpr.equivalence import Equivalence, Verdict
from studyhelp.mathexpr.render import render_text
from studyhelp.mathexpr.systems import is_system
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
from studyhelp.verification.confidence import (
    NON_ADJACENT_MATCH_CONFIDENCE,
    NUMERIC_EQUIVALENCE_CONFIDENCE,
    UNDECIDED_PASSTHROUGH_CONFIDENCE,
)
from studyhelp.verification.engine.matching import NodeMatch, compare, is_valid_transform
from studyhelp.verification.engine.proof import is_proof_problem, verify_proof_step
from studyhelp.verification.engine.student_input import parse_student_value, structured_fields
from studyhelp.verification.frontier import frontier_ids

_TEXT_KINDS = frozenset({"short_answer", "choice"})


def _expected_display(node: StepNode) -> str:
    return str(node.expected_state.get("expr", node.expected_state.get("answer", "")))


class EngineVerifier:
    def __init__(self, topic: str) -> None:
        self.topic = topic

    def verify_step(self, problem_state: ProblemState, student_step: StudentStep) -> VerifyResult:
        problem = problem_state.problem
        if is_proof_problem(problem):
            profile = profile_for_class(problem.ncert_ref.ncert_class)
            return verify_proof_step(
                problem_state, student_step, allowed_heads=profile.allowed_math_heads
            )
        frontier = frontier_ids(problem, problem_state.accepted_step_ids)
        reachable = problem.reachable_step_ids(frontier) if frontier else set()
        nodes = [
            node
            for step_id in sorted(reachable)
            if (node := problem.node(step_id)) is not None and node.check is not None
        ]
        if not nodes:
            return VerifyResult(
                is_valid=False,
                matched_step_id=None,
                confidence=1.0,
                error_signal=ErrorSignal(kind="none", note="no reachable next step"),
            )

        profile = profile_for_class(problem.ncert_ref.ncert_class)
        frontier_nodes = [n for n in nodes if n.step_id in frontier]
        text_allowed = any(n.check is not None and n.check.kind in _TEXT_KINDS for n in nodes)
        try:
            value = parse_student_value(
                student_step.fields,
                allowed_heads=profile.allowed_math_heads,
                text_allowed=text_allowed,
            )
        except ValueError as exc:
            return VerifyResult(
                is_valid=False,
                matched_step_id=None,
                confidence=1.0,
                error_signal=ErrorSignal(kind="malformed", note=str(exc)),
            )
        fields = structured_fields(value)

        matches = [compare(value, node) for node in nodes]
        exact = [m for m in matches if m.level == "exact"]
        if exact:
            return self._accept_milestone(exact, frontier, fields)

        intermediate = self._intermediate(problem, problem_state, value, frontier_nodes)
        partial = any(m.level == "partial" for m in matches)
        if partial or (intermediate is not None and intermediate.verdict is Verdict.EQUIVALENT):
            return VerifyResult(
                is_valid=True,
                matched_step_id=None,
                confidence=(
                    NUMERIC_EQUIVALENCE_CONFIDENCE
                    if intermediate is not None and intermediate.method == "numeric"
                    else 1.0
                ),
                error_signal=ErrorSignal(kind="none", note="valid_intermediate_line"),
                parsed_fields=fields,
            )

        nearest = self._nearest(matches, frontier)
        undecided = any(m.level == "undecided" for m in matches) or (
            intermediate is not None and intermediate.verdict is Verdict.UNDECIDED
        )
        discrepancy = FieldDiscrepancy(
            field="expr" if "expr" in fields else "answer",
            expected=_expected_display(nearest.node),
            actual=fields.get("expr", fields.get("answer")),
        )
        if undecided:
            return VerifyResult(
                is_valid=True,
                matched_step_id=None,
                confidence=UNDECIDED_PASSTHROUGH_CONFIDENCE,
                error_signal=ErrorSignal(
                    kind="field_mismatch",
                    discrepant_fields=[discrepancy],
                    nearest_matched_step_id=nearest.node.step_id,
                    note="low_confidence_passthrough",
                ),
                parsed_fields=fields,
            )

        note = None
        if nearest.level == "wrong_form":
            note = "form:" + ",".join(nearest.failed_forms)
        return VerifyResult(
            is_valid=False,
            matched_step_id=None,
            confidence=1.0,
            field_agreement=0.0,
            error_signal=ErrorSignal(
                kind="field_mismatch",
                discrepant_fields=[discrepancy],
                nearest_matched_step_id=nearest.node.step_id,
                note=note,
            ),
            parsed_fields=fields,
        )

    @staticmethod
    def _accept_milestone(
        exact: list[NodeMatch], frontier: set[str], fields: dict[str, object]
    ) -> VerifyResult:
        # Prefer the most specific milestone (more form constraints — e.g.
        # the collected final `2x + 6` over an unconstrained intermediate
        # it's also equivalent to), then a terminal node (the student
        # finished — D59), then the frontier.
        best = max(
            exact,
            key=lambda m: (
                len(m.node.check.forms) if m.node.check else 0,
                not m.node.next,
                m.node.step_id in frontier,
            ),
        )
        on_frontier = best.node.step_id in frontier
        base_confidence = NUMERIC_EQUIVALENCE_CONFIDENCE if best.method == "numeric" else 1.0
        if on_frontier:
            return VerifyResult(
                is_valid=True,
                matched_step_id=best.node.step_id,
                confidence=base_confidence,
                parsed_fields=dict(fields),
            )
        return VerifyResult(
            is_valid=True,
            matched_step_id=best.node.step_id,
            confidence=min(base_confidence, NON_ADJACENT_MATCH_CONFIDENCE),
            error_signal=ErrorSignal(
                kind="none",
                note="non_adjacent_valid_match",
                nearest_matched_step_id=best.node.step_id,
            ),
            parsed_fields=dict(fields),
        )

    @staticmethod
    def _intermediate(
        problem: Problem,
        problem_state: ProblemState,
        value: MathValue,
        frontier_nodes: list[StepNode],
    ) -> Equivalence | None:
        if not any(n.check is not None and n.check.accepts_intermediate() for n in frontier_nodes):
            return None
        base = base_line(problem, problem_state)
        if base is None:
            return None
        domain = next(
            (
                n.check.domain
                for n in frontier_nodes
                if n.check is not None and n.check.accepts_intermediate()
            ),
            None,
        )
        return is_valid_transform(value, base, domain=domain)

    @staticmethod
    def _nearest(matches: list[NodeMatch], frontier: set[str]) -> NodeMatch:
        # Diagnose against the step the student is actually on: a frontier
        # node, preferring one whose *shape* matched (wrong form beats a
        # flat mismatch, so "simplify it" is the feedback, not "wrong").
        rank = {"wrong_form": 3, "solution_equivalent": 2, "undecided": 1, "mismatch": 0}
        return max(
            matches,
            key=lambda m: (m.node.step_id in frontier, rank.get(m.level, 0)),
        )


def base_line(problem: Problem, problem_state: ProblemState) -> MathValue | None:
    """The line the student's next line must be a valid transform of: their
    last accepted line, else the problem's `given["start"]`."""
    profile = profile_for_class(problem.ncert_ref.ncert_class)
    start = problem.given.get("start")
    if isinstance(start, str):
        try:
            start_value = parse_text(start)
        except ValueError:
            start_value = None
        if start_value is not None and is_system(start_value):
            # Every line of a system problem must follow from the system
            # itself, not from the student's previous line (D104).
            return start_value
    if problem_state.previous_line is not None:
        try:
            return parse_student_value(
                problem_state.previous_line,
                allowed_heads=profile.allowed_math_heads,
                text_allowed=False,
            )
        except ValueError:
            pass
    start = problem.given.get("start")
    if isinstance(start, str):
        try:
            return parse_text(start)
        except ValueError:
            return None
    return None


def render_expected(node: StepNode) -> str:
    """Display form of a node's expected value (worked examples, logs)."""
    from studyhelp.verification.engine.matching import expected_value

    return render_text(expected_value(node))
