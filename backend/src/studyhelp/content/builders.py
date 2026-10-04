"""Authoring builders for engine problems (ARCHITECTURE.md D91, D94):
compact constructors for `StepNode`/`Problem` dicts with check specs, and
student-line fields as the MathLive editor would submit them (via
`to_mathjson`, the exact inverse of the converter the API uses). Used by
the content generators and by tests."""

from typing import Any

from studyhelp.mathexpr import parse_text
from studyhelp.mathexpr.to_mathjson import to_mathjson
from studyhelp.schemas.step_schema import Problem
from studyhelp.schemas.verify import ProblemState, StudentStep


def line(text: str) -> StudentStep:
    return StudentStep(step_type="math_line", fields={"mathjson": to_mathjson(parse_text(text))})


def fields(text: str) -> dict[str, Any]:
    return {"mathjson": to_mathjson(parse_text(text))}


def node(
    step_id: str,
    kind: str,
    expected: str,
    nxt: list[str],
    forms: list[str] | None = None,
    *,
    step_type: str | None = None,
    **check: Any,
) -> dict[str, Any]:
    """`step_type` defaults to the content convention (D99): `answer` for a
    terminal node, `working` for an intermediate one — every topic declares
    hints for the step types its problems use."""
    key = "answer" if kind in ("short_answer", "choice") else "expr"
    return {
        "step_id": step_id,
        "type": step_type or ("working" if nxt else "answer"),
        "expected_state": {key: expected},
        "next": nxt,
        "check": {"kind": kind, "forms": forms or [], **check},
    }


def proof_step(step_id: str, statement: str, reasons: list[str], nxt: list[str]) -> dict[str, Any]:
    """A structured-proof node (D102): `statement` in the authoring grammar
    (`AB = CD`, `AB ∥ CD`, `△ABC ≅ △CDA`), the reasons accepted for it
    (the first is the one a worked example shows), and the statements that
    depend on it."""
    return {
        "step_id": step_id,
        "type": "proof_step",
        "expected_state": {"expr": statement, "reason": reasons[0]},
        "next": nxt,
        "check": {"kind": "proof_step", "forms": [], "reasons": reasons},
    }


def proof_line(statement: str, reason: str) -> StudentStep:
    """A proof line as the editor + reason picker would submit it."""
    return StudentStep(
        step_type="proof_line",
        fields={"mathjson": to_mathjson(parse_text(statement)), "reason": reason},
    )


def problem(
    problem_id: str,
    nodes: list[dict[str, Any]],
    final: dict[str, Any],
    *,
    start: str | None = None,
    student_class: int = 7,
    topic: str = "c07.test",
    chapter: int | None = 1,
    chapter_title: str | None = "Test",
    display_label: str | None = None,
    given: dict[str, Any] | None = None,
) -> Problem:
    full_given: dict[str, Any] = dict(given or {})
    if start is not None:
        full_given["start"] = start
    return Problem.model_validate(
        {
            "problem_id": problem_id,
            "ncert_ref": {
                "class": student_class,
                "chapter": chapter,
                "chapter_title": chapter_title,
                "topic": topic,
            },
            "display_label": display_label or start or problem_id,
            "given": full_given,
            "final_answer": final,
            "step_graph": nodes,
        }
    )


def state(
    p: Problem, accepted: list[str] | None = None, previous: str | None = None
) -> ProblemState:
    return ProblemState(
        problem=p,
        accepted_step_ids=accepted or [],
        previous_line=fields(previous) if previous is not None else None,
    )
