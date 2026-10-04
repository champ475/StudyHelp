"""What the leakage filter v2 (D90) must protect for an engine node, and
which numbers the student can already see — derived from the milestone
itself, never from a hand-maintained field-name list (the D74/D75 failure
mode `protected_fields.py` exists to patch for Class 5)."""

from __future__ import annotations

from collections.abc import Iterable
from fractions import Fraction
from typing import Any

from studyhelp.dialogue.math_leakage import ProtectedMath, visible_numbers_in
from studyhelp.mathexpr.values import ExprValue, RelationValue, symbol
from studyhelp.schemas.step_schema import Problem, StepNode
from studyhelp.verification.engine.matching import ARBITRARY_CONSTANT, expected_value


def protected_math_for_node(node: StepNode | None) -> list[ProtectedMath]:
    if node is None or node.check is None:
        return []
    if node.check.kind in ("short_answer", "choice"):
        # Word answers are protected by v1 via `correct_fields["answer"]`.
        return []
    if node.check.kind == "proof_step" and not node.next:
        # A proof's conclusion is the visible "Prove that ..." — what's
        # secret there is the reason, protected via `correct_fields` (D102).
        return []
    value = expected_value(node)
    protected = [ProtectedMath(value=value, forms=tuple(node.check.forms))]
    if node.check.kind == "antiderivative":
        # "x^3/3" gives the integral away with or without its `+ C` (D106).
        c = symbol(ARBITRARY_CONSTANT)
        if isinstance(value, ExprValue):
            protected.append(ProtectedMath(value=ExprValue(value.expr.subs(c, 0))))
        elif isinstance(value, RelationValue):
            protected.append(ProtectedMath(value=ExprValue(value.rhs.subs(c, 0))))
    return protected


def _flatten_visible(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, int | float) and not isinstance(value, bool):
        yield str(value)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _flatten_visible(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _flatten_visible(item)


def visible_numbers_for(problem: Problem, *extra_texts: str) -> frozenset[Fraction]:
    """Numbers shown to the student: the problem label, its `given` values
    (which `api/routes/problems.py` already sends to the browser), and any
    extra text (their own submitted lines)."""
    texts = [problem.display_label, *_flatten_visible(problem.given), *extra_texts]
    return visible_numbers_in(texts)
