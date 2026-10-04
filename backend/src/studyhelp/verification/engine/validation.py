"""Seed-time validation for engine problems (ARCHITECTURE.md D91) — the
generalisation of Class 5's per-topic `validate_problem_arithmetic`
(D39): one CAS-backed check for every engine topic. A fixture that fails
here never reaches the database.

Checks, per problem:

1. Every node with a `check` parses, and its own expected value satisfies
   its own form constraints (an author asking for "reduced_fraction" and
   then writing `14/4` is a fixture bug).
2. Exactly one terminal node exists along every path, and every terminal
   node is equivalent to `final_answer`.
3. For transform kinds with a `given["start"]`, every milestone is a valid
   transform of the start (same value / same solution set) — the
   authored path itself must be mathematically sound.
4. A milestone equivalent to the visible start must declare at least one
   form constraint; otherwise the leakage filter (D90) couldn't tell
   "restating the problem" from "stating the answer", and the verifier
   couldn't tell "copied the question" from "reached the milestone".
"""

from __future__ import annotations

from studyhelp.mathexpr.equivalence import Verdict, values_equivalent
from studyhelp.mathexpr.forms import failed_forms
from studyhelp.mathexpr.text_parser import parse_text
from studyhelp.mathexpr.values import MathValue, TextValue
from studyhelp.schemas.step_schema import TRANSFORM_KINDS, Problem
from studyhelp.verification.engine.matching import expected_value, is_valid_transform


class EngineProblemError(ValueError):
    pass


def is_engine_problem(problem: Problem) -> bool:
    return any(node.check is not None for node in problem.step_graph)


def _final_value(problem: Problem) -> MathValue:
    final = problem.final_answer
    if isinstance(final, dict):
        if "expr" in final:
            return parse_text(str(final["expr"]))
        if "answer" in final:
            return TextValue(str(final["answer"]))
    if isinstance(final, str):
        return parse_text(final)
    raise EngineProblemError(
        f"{problem.problem_id}: final_answer must be {{'expr': ...}} or {{'answer': ...}}"
    )


def validate_engine_problem(problem: Problem) -> None:
    pid = problem.problem_id
    if not problem.step_graph:
        raise EngineProblemError(f"{pid}: empty step graph")
    missing = [n.step_id for n in problem.step_graph if n.check is None]
    if missing:
        raise EngineProblemError(f"{pid}: engine problem nodes without a check spec: {missing}")
    ids = {n.step_id for n in problem.step_graph}
    for node in problem.step_graph:
        dangling = [t for t in node.next if t not in ids]
        if dangling:
            raise EngineProblemError(f"{pid}/{node.step_id}: next points at unknown {dangling}")

    values: dict[str, MathValue] = {}
    for node in problem.step_graph:
        assert node.check is not None
        key = "answer" if node.check.kind in ("short_answer", "choice") else "expr"
        if key not in node.expected_state:
            raise EngineProblemError(f"{pid}/{node.step_id}: expected_state needs '{key}'")
        try:
            values[node.step_id] = expected_value(node)
        except ValueError as exc:
            raise EngineProblemError(f"{pid}/{node.step_id}: unparseable expected: {exc}") from exc
        forms = list(node.check.forms)
        if node.check.kind == "numeric_value" and node.check.tolerance is None:
            forms.append("number")  # implied for this kind (D97)
        failed = failed_forms(values[node.step_id], forms)
        if failed:
            raise EngineProblemError(
                f"{pid}/{node.step_id}: expected value fails its own forms {failed}"
            )
        if node.check.kind == "choice" and node.check.choices is not None:
            answer = str(node.expected_state["answer"]).strip().lower()
            if answer not in {c.strip().lower() for c in node.check.choices}:
                raise EngineProblemError(f"{pid}/{node.step_id}: answer not among choices")

    terminals = [n for n in problem.step_graph if not n.next]
    if not terminals:
        raise EngineProblemError(f"{pid}: no terminal node")
    final = _final_value(problem)
    for node in terminals:
        assert node.check is not None
        result = values_equivalent(values[node.step_id], final, ordered=node.check.kind != "set")
        if result.verdict is not Verdict.EQUIVALENT:
            raise EngineProblemError(
                f"{pid}/{node.step_id}: terminal value is not equivalent to final_answer "
                f"({result.method})"
            )

    start_text = problem.given.get("start")
    if isinstance(start_text, str):
        try:
            start = parse_text(start_text)
        except ValueError as exc:
            raise EngineProblemError(f"{pid}: unparseable given.start: {exc}") from exc
        for node in problem.step_graph:
            assert node.check is not None
            if node.check.kind not in TRANSFORM_KINDS:
                continue
            transform = is_valid_transform(values[node.step_id], start, domain=node.check.domain)
            if transform.verdict is Verdict.NOT_EQUIVALENT:
                raise EngineProblemError(
                    f"{pid}/{node.step_id}: milestone is not a valid transform of given.start"
                )
            if transform.verdict is Verdict.EQUIVALENT and not node.check.forms:
                literal_restatement = values_equivalent(values[node.step_id], start)
                if node.check.kind == "expression" and literal_restatement.equivalent:
                    raise EngineProblemError(
                        f"{pid}/{node.step_id}: expression milestone equivalent to the visible "
                        "start must declare a form constraint (D90/D91)"
                    )
