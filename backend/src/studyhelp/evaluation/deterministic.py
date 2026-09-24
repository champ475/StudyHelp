"""Evaluation sets for the two deterministic stages: `verify` and the
buggy-rule half of `classify` (ARCHITECTURE.md D86). No LLM calls — these
run in seconds and are cheap enough to regenerate on every calibration run.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from studyhelp.calibration.scoring import verify_tier
from studyhelp.classification.rule_matcher import match_buggy_rule
from studyhelp.evaluation.bug_injection import BUG_SPECS, InjectedCase, inject_all, slips
from studyhelp.evaluation.render import LIGHT_CHECK_TOPICS, render
from studyhelp.schemas.step_schema import Problem, StepNode
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification import registry

# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VerifyCase:
    problem_id: str
    topic: str
    accepted_step_ids: tuple[str, ...]
    text: str
    truth_valid: bool
    """Independent oracle: the submitted fields equal the expected state of
    some node still reachable from this position (plain equality, plus value
    equality for fraction final answers) — not the verifier's own matcher."""
    origin: str


@dataclass(frozen=True)
class VerifyOutcome:
    case: VerifyCase
    tier: str
    raw: float
    predicted_valid: bool
    field_agreement: float | None = None

    @property
    def correct(self) -> bool:
        return self.predicted_valid == self.case.truth_valid

    @property
    def legacy_raw(self) -> float:
        """What D84 logged for this verdict before D86 unified the raw
        semantics: `1 - agreement` on a grammar-parsed reject in the six
        non-subtraction heavy topics, otherwise the same value."""
        if (
            self.tier == "tier=reject_field_mismatch"
            and self.case.topic != "subtraction_with_borrowing"
            and self.field_agreement is not None
        ):
            return round(1.0 - self.field_agreement, 4)
        return self.raw


def _paths_to_each_node(problem: Problem) -> dict[str, tuple[str, ...]]:
    """Shortest accepted-step prefix that makes each node part of the
    frontier (BFS from the entry nodes)."""
    prefix: dict[str, tuple[str, ...]] = {}
    queue: list[tuple[str, tuple[str, ...]]] = [(e, ()) for e in problem.entry_step_ids()]
    while queue:
        step_id, before = queue.pop(0)
        if step_id in prefix:
            continue
        prefix[step_id] = before
        node = problem.node(step_id)
        if node is not None:
            queue.extend((n, (*before, step_id)) for n in node.next)
    return prefix


def _normalize(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _same_value(topic: str, node: StepNode, fields: dict[str, Any]) -> bool:
    if fields == node.expected_state:
        return True
    if topic == "fractions_addition" and node.type == "write_final_answer":
        exp = node.expected_state
        try:
            return bool(fields["num"] * exp["den"] == exp["num"] * fields["den"])
        except (KeyError, TypeError):
            return False
    if topic in LIGHT_CHECK_TOPICS:
        return (
            str(fields.get("answer", "")).strip().lower()
            == str(node.expected_state["answer"]).strip().lower()
        )
    return False


def _oracle(topic: str, node: StepNode, reachable: list[StepNode], fields: dict[str, Any]) -> bool:
    """Correct iff the submission is some reachable node's correct step —
    same step type with equal values, or (D59 skip-ahead) textually
    identical to another reachable node's own correct submission, whatever
    its type."""
    text = _normalize(render(topic, node.type, fields))
    return any(
        (r.type == node.type and _same_value(topic, r, fields))
        or _normalize(render(topic, r.type, dict(r.expected_state))) == text
        for r in reachable
    )


def _perturbations(problem: Problem, node: StepNode) -> list[tuple[str, dict[str, Any]]]:
    topic = problem.ncert_ref.topic
    if topic in LIGHT_CHECK_TOPICS:
        return []
    out = [(f"slip:{label}", fields) for label, fields in slips(problem, node)]
    c = node.expected_state
    for key, value in c.items():
        if isinstance(value, bool):
            out.append((f"flip:{key}", {**c, key: not value}))
        elif key == "op" and value in ("<", ">", "=", "+", "-"):
            alt = {"<": ">", ">": "<", "=": "<", "+": "-", "-": "+"}[value]
            out.append((f"flip:{key}", {**c, key: alt}))
        elif isinstance(value, list) and value:
            out.append((f"drop_last:{key}", {**c, key: value[:-1]}))
    return out


def _light_check_distractors(problems: list[Problem], topic: str, node: StepNode) -> list[str]:
    answers = {
        str(n.expected_state["answer"]).strip()
        for p in problems
        if p.ncert_ref.topic == topic
        for n in p.step_graph
    }
    correct = str(node.expected_state["answer"]).strip()
    return sorted(a for a in answers if a.lower() != correct.lower())


def build_verify_cases(problems: list[Problem]) -> list[VerifyCase]:
    bug_cases_by_node: dict[tuple[str, str], list[InjectedCase]] = defaultdict(list)
    for case in inject_all(problems):
        if case.true_bug_code is not None:
            bug_cases_by_node[(case.problem_id, case.step_id)].append(case)

    cases: list[VerifyCase] = []
    for problem in problems:
        topic = problem.ncert_ref.topic
        prefixes = _paths_to_each_node(problem)
        for step_id, accepted in prefixes.items():
            node = problem.node(step_id)
            if node is None:
                continue
            frontier_ids = (
                set(problem.entry_step_ids())
                if not accepted
                else {n for s in accepted if (a := problem.node(s)) for n in a.next}
            )
            # Already-accepted steps are not valid *next* submissions, even
            # though the verifier's frontier union can still contain them.
            reachable = [
                n
                for sid in problem.reachable_step_ids(frontier_ids)
                if sid not in accepted and (n := problem.node(sid))
            ]

            def add(
                fields: dict[str, Any],
                origin: str,
                truth: bool | None = None,
                *,
                _problem: Problem = problem,
                _node: StepNode = node,
                _accepted: tuple[str, ...] = accepted,
                _reachable: list[StepNode] = reachable,
            ) -> None:
                topic_ = _problem.ncert_ref.topic
                try:
                    text = render(topic_, _node.type, fields)
                except (KeyError, ValueError):
                    return
                cases.append(
                    VerifyCase(
                        problem_id=_problem.problem_id,
                        topic=topic_,
                        accepted_step_ids=_accepted,
                        text=text,
                        truth_valid=(
                            _oracle(topic_, _node, _reachable, fields) if truth is None else truth
                        ),
                        origin=origin,
                    )
                )

            # The node's own correct step, from the position where it is next.
            add(dict(node.expected_state), "correct:frontier", truth=True)
            # Skip-ahead: every further reachable node's correct step (D59).
            for later in reachable:
                if later.step_id in frontier_ids:
                    continue
                try:
                    text = render(topic, later.type, dict(later.expected_state))
                except (KeyError, ValueError):
                    continue
                cases.append(
                    VerifyCase(
                        problem_id=problem.problem_id,
                        topic=topic,
                        accepted_step_ids=accepted,
                        text=text,
                        truth_valid=True,
                        origin="correct:non_adjacent",
                    )
                )
            for origin, fields in _perturbations(problem, node):
                add(fields, origin)
            for bug_case in bug_cases_by_node[(problem.problem_id, node.step_id)]:
                add(bug_case.student, bug_case.origin)
            if topic in LIGHT_CHECK_TOPICS:
                for distractor in _light_check_distractors(problems, topic, node):
                    add({"answer": distractor}, "distractor")
            for junk in ("abc", "?", "12 apples and 3"):
                cases.append(
                    VerifyCase(
                        problem_id=problem.problem_id,
                        topic=topic,
                        accepted_step_ids=accepted,
                        text=junk,
                        truth_valid=False,
                        origin="malformed",
                    )
                )
    return cases


def run_verify_cases(problems: list[Problem], cases: list[VerifyCase]) -> list[VerifyOutcome]:
    by_id = {p.problem_id: p for p in problems}
    outcomes: list[VerifyOutcome] = []
    for case in cases:
        problem = by_id[case.problem_id]
        result = registry.get(case.topic).verify_step(
            ProblemState(problem=problem, accepted_step_ids=list(case.accepted_step_ids)),
            StudentStep(step_type="free_text", fields={"text": case.text}),
        )
        outcomes.append(
            VerifyOutcome(
                case=case,
                tier=f"tier={verify_tier(result)}",
                raw=result.confidence,
                predicted_valid=result.is_valid,
                field_agreement=result.field_agreement,
            )
        )
    return outcomes


# ---------------------------------------------------------------------------
# classify — buggy-rule matcher
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RuleOutcome:
    case: InjectedCase
    fired_bug_code: str | None
    """First-match-wins result, exactly as the pipeline sees it."""
    all_fired: tuple[str, ...]
    """Every signature that fires on this case — exposes collisions the
    first-match ordering hides."""

    @property
    def correct(self) -> bool:
        return self.fired_bug_code == self.case.true_bug_code


def _all_firing(
    step_type: str, correct: dict[str, Any], student: dict[str, Any]
) -> tuple[str, ...]:
    from studyhelp.classification import rule_matcher

    return tuple(
        spec.bug_code
        for spec in rule_matcher._MATCHERS
        if spec.applies_to == step_type and spec.matcher(correct, student)
    )


def run_rule_cases(cases: list[InjectedCase]) -> list[RuleOutcome]:
    outcomes = []
    for case in cases:
        match = match_buggy_rule(case.step_type, case.correct, case.student)
        outcomes.append(
            RuleOutcome(
                case=case,
                fired_bug_code=match.bug_code if match else None,
                all_fired=_all_firing(case.step_type, case.correct, case.student),
            )
        )
    return outcomes


def rule_confusion(outcomes: list[RuleOutcome]) -> dict[str, dict[str, int]]:
    """fired bug code -> {true origin bug code or "slip": count}."""
    table: dict[str, Counter[str]] = defaultdict(Counter)
    for o in outcomes:
        if o.fired_bug_code is None:
            continue
        table[o.fired_bug_code][o.case.true_bug_code or "slip"] += 1
    return {k: dict(v) for k, v in sorted(table.items())}


def bug_spec_coverage(cases: list[InjectedCase]) -> dict[str, int]:
    counts = Counter(c.true_bug_code for c in cases if c.true_bug_code)
    return {spec.bug_code: counts.get(spec.bug_code, 0) for spec in BUG_SPECS}
