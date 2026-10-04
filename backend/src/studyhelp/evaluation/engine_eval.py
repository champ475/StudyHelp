"""Evaluation sets for the Classes 6–12 deterministic stages (ARCHITECTURE.md
D109): the engine verifier (D91, D102, D104–D108) and its deterministic
classifiers (malrules D92, proof-error mapping D102). No LLM calls.

Every case's truth comes from how it was *constructed*, cross-checked by an
oracle that never calls the verifier's own matching code:

- **valid**: the authored milestone; a later milestone (skip-ahead); the
  milestone with its sides swapped; an equation milestone scaled on both
  sides where intermediate lines are allowed; the right choice; a proof
  statement with an accepted reason; a restated given.
- **invalid**: the milestone perturbed (+1, negated) — dropped when the
  oracle finds it still equal to some reachable milestone or to the line
  it transforms; each malrule's wrong rewrite of the base line; a wrong
  choice; a proof statement with a wrong reason, ahead of its premises,
  with its triangles' vertices mismatched, or simply false; malformed
  input.

The oracle (`_oracle_equal`) uses plain sympy — `simplify(a − b) == 0` on
expressions, `solveset` equality on single-variable relations — not the
verifier's numeric-probe equivalence, so the calibration measures the
verifier against something independent of it.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import partial
from typing import Any

import sympy

from studyhelp.calibration.scoring import verify_tier
from studyhelp.classification.malrules.library import load_malrules, match_malrule
from studyhelp.classification.malrules.transforms import TRANSFORMS, MalruleContext
from studyhelp.curriculum.profiles import profile_for_class
from studyhelp.mathexpr import builders as b
from studyhelp.mathexpr.equivalence import exactify
from studyhelp.mathexpr.geometry import triangle, triangle_points
from studyhelp.mathexpr.text_parser import parse_text
from studyhelp.mathexpr.to_mathjson import to_mathjson
from studyhelp.mathexpr.values import (
    ExprValue,
    FactValue,
    MathValue,
    RelationOp,
    RelationValue,
    SequenceValue,
    TextValue,
)
from studyhelp.schemas.step_schema import Problem, StepNode
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification.engine import EngineVerifier
from studyhelp.verification.engine.matching import expected_value
from studyhelp.verification.engine.proof import is_proof_problem
from studyhelp.verification.engine.verifier import base_line

_FLIP: dict[str, RelationOp] = {
    "=": "=", "<": ">", ">": "<", "<=": ">=", ">=": "<=", "!=": "!="
}  # fmt: skip


@dataclass(frozen=True)
class EngineCase:
    problem_id: str
    band: str
    topic: str
    kind: str
    accepted: tuple[str, ...]
    previous: dict[str, Any] | None
    fields: dict[str, Any]
    truth_valid: bool
    origin: str
    true_bug: str | None = None
    """The rewrite that produced an invalid line: a malrule transform name,
    or `PROOF-<error>` — None for slips and valid lines."""
    eligible: tuple[str, ...] = field(default=())
    """Classifier codes that could fire on this case (for false-fire rates)."""


@dataclass(frozen=True)
class EngineOutcome:
    case: EngineCase
    tier: str
    raw: float
    predicted_valid: bool
    fired: str | None
    """What the deterministic classifier said for an invalid verdict: the
    fired malrule's transform, or `PROOF-<error>` from the verifier note."""

    @property
    def correct(self) -> bool:
        return self.predicted_valid == self.case.truth_valid


# --- oracle ----------------------------------------------------------------------


def _oracle_equal(a: MathValue, b_: MathValue) -> bool:
    try:
        if isinstance(a, ExprValue) and isinstance(b_, ExprValue):
            return bool(sympy.simplify(exactify(a.expr) - exactify(b_.expr)) == 0)
        if isinstance(a, RelationValue) and isinstance(b_, RelationValue):
            da = exactify(a.lhs) - exactify(a.rhs)
            db = exactify(b_.lhs) - exactify(b_.rhs)
            symbols = sorted(da.free_symbols | db.free_symbols, key=str)
            if a.op != b_.op and a.op != _FLIP.get(b_.op):
                return False
            if len(symbols) != 1:
                return bool(sympy.simplify(da - db) == 0 or sympy.simplify(da + db) == 0)
            x = symbols[0]
            make = {
                "=": sympy.Eq, "<": sympy.Lt, ">": sympy.Gt, "<=": sympy.Le, ">=": sympy.Ge,
            }  # fmt: skip
            sa = sympy.solveset(make[a.op](da, 0), x, sympy.S.Reals)
            sb = sympy.solveset(make[b_.op](db, 0), x, sympy.S.Reals)
            return bool(sa == sb)
        if isinstance(a, SequenceValue) and isinstance(b_, SequenceValue):
            return len(a.items) == len(b_.items) and all(
                _oracle_equal(x, y) for x, y in zip(a.items, b_.items, strict=True)
            )
    except (TypeError, ValueError, ArithmeticError, NotImplementedError, RecursionError):
        return True  # unsure → treat as "might be equal" so the case is dropped
    return False


# --- case construction -----------------------------------------------------------


def _new_case(
    fields: dict[str, Any],
    truth: bool,
    origin: str,
    bug: str | None = None,
    **context: Any,
) -> EngineCase:
    return EngineCase(fields=fields, truth_valid=truth, origin=origin, true_bug=bug, **context)


def _main_path(problem: Problem) -> list[StepNode]:
    path: list[StepNode] = []
    current = problem.step_graph[0]
    while True:
        path.append(current)
        if not current.next:
            return path
        nxt = problem.node(current.next[0])
        assert nxt is not None
        current = nxt


def _fields(value: MathValue) -> dict[str, Any]:
    if isinstance(value, TextValue):
        return {"text": value.text}
    return {"mathjson": to_mathjson(value)}


def _perturb(value: MathValue) -> list[tuple[str, MathValue]]:
    one = b.number(1)
    if isinstance(value, ExprValue):
        return [("slip:plus_one", ExprValue(b.add(value.expr, one))),
                ("slip:negate", ExprValue(b.mul(b.number(-1), value.expr)))]  # fmt: skip
    if isinstance(value, RelationValue):
        return [("slip:plus_one", RelationValue(value.lhs, value.op, b.add(value.rhs, one))),
                ("slip:negate", RelationValue(value.lhs, value.op, b.mul(b.number(-1), value.rhs)))]  # fmt: skip
    if isinstance(value, SequenceValue) and value.items:
        first, *rest = value.items
        return [
            (label, SequenceValue(items=(changed, *rest), bracket=value.bracket))
            for label, changed in _perturb(first)
        ]
    return []


def _scale(value: MathValue) -> MathValue:
    two = b.number(2)
    if isinstance(value, RelationValue):
        return RelationValue(value.lhs, value.op, b.mul(two, value.rhs))
    assert isinstance(value, ExprValue)
    return ExprValue(b.mul(two, value.expr))


def _malrule_codes(topic: str, kind: str) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                s.transform
                for s in load_malrules()
                if kind in s.applies_to_kinds and (topic in s.topics or "*" in s.topics)
            }
        )
    )


def _engine_cases(problem: Problem, band: str) -> Iterable[EngineCase]:
    topic = problem.ncert_ref.topic
    path = _main_path(problem)
    for index, node in enumerate(path):
        assert node.check is not None
        kind = node.check.kind
        accepted = tuple(n.step_id for n in path[:index])
        previous_node = path[index - 1] if index else None
        previous = None
        if previous_node is not None and previous_node.check is not None:
            prev_value = expected_value(previous_node)
            if not isinstance(prev_value, TextValue):
                previous = _fields(prev_value)
        value = expected_value(node)
        state = ProblemState(
            problem=problem, accepted_step_ids=list(accepted), previous_line=previous
        )
        base = base_line(problem, state)
        later = [expected_value(n) for n in path[index + 1 :]]
        eligible = _malrule_codes(topic, kind)

        case = partial(
            _new_case,
            problem_id=problem.problem_id,
            band=band,
            topic=topic,
            kind=kind,
            accepted=accepted,
            previous=previous,
            eligible=eligible,
        )

        yield case(_fields(value), True, "correct:frontier")
        for skipped in later:
            yield case(_fields(skipped), True, "correct:non_adjacent")
        if kind in ("short_answer", "choice"):
            for choice in node.check.choices or []:
                if choice.strip().lower() != str(node.expected_state["answer"]).strip().lower():
                    yield case({"text": choice}, False, "distractor")
            continue
        if isinstance(value, RelationValue):
            yield case(
                _fields(RelationValue(value.rhs, _FLIP[value.op], value.lhs)),
                True,
                "correct:swapped",
            )
            if node.check.accepts_intermediate() and base is not None and value.op == "=":
                two = b.number(2)
                scaled = RelationValue(b.mul(two, value.lhs), "=", b.mul(two, value.rhs))
                yield case(_fields(scaled), True, "correct:intermediate_scaled")
        reachable = [value, *later]
        perturbations = _perturb(value)
        if kind == "antiderivative":
            # F + C + 1 is still an antiderivative; 2F + C is not.
            perturbations = [("slip:double", _scale(value))]
        for origin, wrong in perturbations:
            if any(_oracle_equal(wrong, r) for r in reachable):
                continue
            if (
                node.check.accepts_intermediate()
                and base is not None
                and _oracle_equal(wrong, base)
            ):
                continue
            yield case(_fields(wrong), False, origin)
        if base is not None:
            context = MalruleContext(base=base, correct=value)
            for transform in eligible:
                try:
                    candidates = TRANSFORMS[transform](context)
                except (TypeError, ValueError, ArithmeticError, AttributeError):
                    continue
                for candidate in candidates[:2]:
                    if any(_oracle_equal(candidate, r) for r in reachable):
                        continue
                    if _oracle_equal(candidate, base):
                        continue
                    yield case(_fields(candidate), False, f"malrule:{transform}", transform)
        yield case({"mathjson": ["Error", "'missing'"]}, False, "malformed")


def _swap_correspondence(value: FactValue) -> FactValue | None:
    points = triangle_points(value.rhs)
    if points is None:
        return None
    return FactValue(value.kind, value.lhs, triangle(points[1] + points[0] + points[2]))


_PROOF_CODES = ("PROOF-wrong_reason", "PROOF-premise_missing", "PROOF-correspondence")


def _proof_cases(problem: Problem, band: str) -> Iterable[EngineCase]:
    topic = problem.ncert_ref.topic
    reasons = [str(r) for r in problem.given.get("reasons", [])]
    order = list(problem.step_graph)
    for index, node in enumerate(order):
        assert node.check is not None
        accepted = tuple(n.step_id for n in order[:index])
        value = expected_value(node)

        case = partial(
            _new_case,
            problem_id=problem.problem_id,
            band=band,
            topic=topic,
            kind="proof_step",
            accepted=accepted,
            previous=None,
            eligible=_PROOF_CODES,
        )

        statement = to_mathjson(value)
        good = {r.lower() for r in node.check.reasons or []}
        yield case(
            {"mathjson": statement, "reason": node.expected_state["reason"]},
            True,
            "correct:frontier",
        )
        for reason in reasons:
            if reason.lower() not in good:
                yield case(
                    {"mathjson": statement, "reason": reason},
                    False,
                    "proof:wrong_reason",
                    "PROOF-wrong_reason",
                )
        for later in order[index + 1 :]:
            premises = {m.step_id for m in order if later.step_id in m.next}
            if not premises <= set(accepted):
                later_value = expected_value(later)
                assert later.check is not None
                yield case(
                    {
                        "mathjson": to_mathjson(later_value),
                        "reason": later.expected_state["reason"],
                    },
                    False,
                    "proof:premise_missing",
                    "PROOF-premise_missing",
                )
                break
        if isinstance(value, FactValue):
            swapped = _swap_correspondence(value)
            if swapped is not None:
                yield case(
                    {"mathjson": to_mathjson(swapped), "reason": node.expected_state["reason"]},
                    False,
                    "proof:correspondence",
                    "PROOF-correspondence",
                )
        if isinstance(value, RelationValue):
            false = RelationValue(value.lhs, "=", b.add(value.rhs, b.number(1)))
            yield case(
                {"mathjson": to_mathjson(false), "reason": node.expected_state["reason"]},
                False,
                "proof:false_statement",
            )
        for fact in problem.given.get("facts", [])[:1]:
            yield case(
                {"mathjson": to_mathjson(parse_text(str(fact))), "reason": "Given"},
                True,
                "correct:restated_given",
            )


def build_engine_cases(
    problems: list[Problem], *, max_per_topic: int | None = None, seed: int = 7
) -> list[EngineCase]:
    rng = random.Random(seed)
    by_topic: dict[str, list[Problem]] = defaultdict(list)
    for p in problems:
        by_topic[p.ncert_ref.topic].append(p)
    cases: list[EngineCase] = []
    for topic in sorted(by_topic):
        chosen = by_topic[topic]
        if max_per_topic is not None and len(chosen) > max_per_topic:
            chosen = rng.sample(chosen, max_per_topic)
        for problem in chosen:
            band = profile_for_class(problem.ncert_ref.ncert_class).band
            builder = _proof_cases if is_proof_problem(problem) else _engine_cases
            cases.extend(builder(problem, band))
    return cases


# --- running -----------------------------------------------------------------------


def _fired(case: EngineCase, problem: Problem, result: Any) -> str | None:
    note = result.error_signal.note if result.error_signal else None
    if case.kind == "proof_step":
        return (
            f"PROOF-{note.removeprefix('proof:')}"
            if note and note.startswith("proof:") and not result.is_valid
            else None
        )
    if result.is_valid or case.true_bug is None and not case.origin.startswith("slip"):
        return None
    node_id = result.error_signal.nearest_matched_step_id if result.error_signal else None
    node = problem.node(node_id) if node_id else None
    if node is None or node.check is None:
        return None
    state = ProblemState(
        problem=problem, accepted_step_ids=list(case.accepted), previous_line=case.previous
    )
    base = base_line(problem, state)
    try:
        from studyhelp.verification.engine.student_input import parse_student_value

        student = parse_student_value(
            case.fields,
            allowed_heads=profile_for_class(problem.ncert_ref.ncert_class).allowed_math_heads,
            text_allowed=False,
        )
    except ValueError:
        return None
    match = match_malrule(
        topic=case.topic,
        kind=node.check.kind,
        base=base,
        correct=expected_value(node),
        student=student,
    )
    return match.spec.transform if match else None


def run_engine_cases(problems: list[Problem], cases: list[EngineCase]) -> list[EngineOutcome]:
    by_id = {p.problem_id: p for p in problems}
    outcomes: list[EngineOutcome] = []
    for case in cases:
        problem = by_id[case.problem_id]
        step_type = "proof_line" if case.kind == "proof_step" else "math_line"
        result = EngineVerifier(case.topic).verify_step(
            ProblemState(
                problem=problem, accepted_step_ids=list(case.accepted), previous_line=case.previous
            ),
            StudentStep(step_type=step_type, fields=case.fields),
        )
        tier = verify_tier(result)
        outcomes.append(
            EngineOutcome(
                case=case,
                tier=f"band={case.band}|tier={tier}",
                raw=result.confidence,
                predicted_valid=result.is_valid,
                fired=_fired(case, problem, result),
            )
        )
    return outcomes


def classifier_counts(outcomes: list[EngineOutcome]) -> dict[str, dict[str, int]]:
    """Per classifier code: TP / FN on its own injections, FP / TN on every
    other invalid case where it was eligible (other rewrites and slips)."""
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for o in outcomes:
        if o.case.truth_valid or o.case.origin == "slip:negate":
            # A negated answer *is* the sign-flip malrule's rewrite, so it
            # can't serve as a neutral control for false-fire rates.
            continue
        for code in o.case.eligible:
            own = o.case.true_bug == code
            fired = o.fired == code
            key = ("tp" if fired else "fn") if own else ("fp" if fired else "tn")
            counts[code][key] += 1
    return {
        code: {k: c.get(k, 0) for k in ("tp", "fn", "fp", "tn")}
        for code, c in sorted(counts.items())
    }
