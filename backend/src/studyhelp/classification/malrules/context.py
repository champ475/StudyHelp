"""Builds the malrule matcher's input for one wrong engine line
(ARCHITECTURE.md D92) from what the sessions route already has."""

from __future__ import annotations

from typing import Any

from studyhelp.classification.malrules.library import EngineErrorContext
from studyhelp.mathexpr.text_parser import parse_text
from studyhelp.schemas.step_schema import StepNode
from studyhelp.schemas.verify import ProblemState
from studyhelp.verification.engine.matching import expected_value
from studyhelp.verification.engine.verifier import base_line


def build_engine_context(
    problem_state: ProblemState,
    node: StepNode | None,
    parsed_fields: dict[str, Any],
    verifier_note: str | None = None,
) -> EngineErrorContext | None:
    """`None` for anything the malrule engine doesn't apply to: Class 5
    nodes (no check spec), word answers, or a line with no parsed form.
    `parsed_fields["expr"]` is the verifier's own render of the student's
    MathJSON (never raw student text — D12/D87), so re-parsing it with the
    restricted grammar is exact."""
    if node is None or node.check is None or node.check.kind in ("short_answer", "choice"):
        return None
    text = parsed_fields.get("expr")
    if not isinstance(text, str):
        return None
    try:
        student = parse_text(text)
    except ValueError:
        return None
    if node.check.kind == "proof_step":
        proof_error = (
            verifier_note.removeprefix("proof:")
            if verifier_note and verifier_note.startswith("proof:")
            else None
        )
        return EngineErrorContext(
            kind="proof_step",
            base=None,
            correct=expected_value(node),
            student=student,
            proof_error=proof_error,
        )
    return EngineErrorContext(
        kind=node.check.kind,
        base=base_line(problem_state.problem, problem_state),
        correct=expected_value(node),
        student=student,
    )
