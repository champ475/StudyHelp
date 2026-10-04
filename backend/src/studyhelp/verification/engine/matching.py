"""Comparing one student line against one milestone node, by the node's
`StepCheckSpec.kind` (ARCHITECTURE.md D91).

A comparison has four possible outcomes:

- `exact` — equivalent *and* in every required form: this line IS the
  milestone (for relations: side-for-side, not merely the same solutions).
- `wrong_form` — equivalent, but fails a form constraint (`14/4` where a
  reduced fraction is required, `3x - x + 6` where collected terms are).
- `solution_equivalent` — relations only: same solution set, different
  sides (`2x = 7` against milestone `x = 7/2`). Never a milestone match;
  it can still be a valid *intermediate* line (verifier decides).
- `mismatch` / `undecided` — decisively different / can't tell.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import sympy

from studyhelp.mathexpr.calculus import claimed_value
from studyhelp.mathexpr.equivalence import (
    Equivalence,
    Verdict,
    exactify,
    exprs_equivalent,
    relation_sides_match,
    relations_equivalent,
    values_equivalent,
)
from studyhelp.mathexpr.forms import failed_forms, is_number_literal
from studyhelp.mathexpr.systems import (
    as_root_list,
    disjunction_equivalent,
    implied_by_system,
    is_system,
)
from studyhelp.mathexpr.text_parser import parse_text
from studyhelp.mathexpr.values import (
    ExprValue,
    MathValue,
    RelationValue,
    SequenceValue,
    TextValue,
    symbol,
)
from studyhelp.schemas.step_schema import StepCheckSpec, StepNode

MatchLevel = Literal[
    "exact", "wrong_form", "solution_equivalent", "partial", "mismatch", "undecided"
]


@dataclass(frozen=True)
class NodeMatch:
    node: StepNode
    level: MatchLevel
    method: str
    failed_forms: tuple[str, ...] = field(default=())


def _normalize_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def expected_value(node: StepNode) -> MathValue:
    """Parse a node's authored expected value. Authoring errors surface at
    seed time (`validation.py`), so a failure here is a programming bug."""
    spec = node.check
    assert spec is not None
    if spec.kind in ("short_answer", "choice"):
        return TextValue(str(node.expected_state["answer"]))
    value = parse_text(str(node.expected_state["expr"]))
    if spec.kind == "set" and isinstance(value, SequenceValue):
        return SequenceValue(items=value.items, bracket="brace")
    return value


def _from_equivalence(
    node: StepNode, value: MathValue, result: Equivalence, spec: StepCheckSpec
) -> NodeMatch:
    if result.verdict is Verdict.UNDECIDED:
        return NodeMatch(node, "undecided", result.method)
    if result.verdict is Verdict.NOT_EQUIVALENT:
        return NodeMatch(node, "mismatch", result.method)
    failed = tuple(failed_forms(value, spec.forms))
    if failed:
        return NodeMatch(node, "wrong_form", result.method, failed)
    return NodeMatch(node, "exact", result.method)


def compare(value: MathValue, node: StepNode) -> NodeMatch:
    spec = node.check
    assert spec is not None
    expected = expected_value(node)

    # `∫₀¹ x² dx = 1/3`, `lim … = 4`, `d/dx(x³) = 3x²`: a calculus object
    # stated equal to a value claims that value — accepted only if the
    # statement is itself true (D108).
    if (
        spec.kind in ("numeric_value", "expression", "antiderivative")
        and isinstance(value, RelationValue)
        and value.op == "="
    ):
        claimed = claimed_value(value.lhs, value.rhs)
        if claimed is not None:
            if spec.kind != "antiderivative":
                truth = exprs_equivalent(value.lhs, value.rhs)
                if truth.verdict is Verdict.NOT_EQUIVALENT:
                    return NodeMatch(node, "mismatch", "false_calculus_statement")
            value = ExprValue(claimed)

    if spec.kind in ("short_answer", "choice"):
        if not isinstance(value, TextValue):
            return NodeMatch(node, "mismatch", "shape_mismatch")
        same = _normalize_text(value.text) == _normalize_text(str(expected_text(expected)))
        return NodeMatch(node, "exact" if same else "mismatch", "text")

    if spec.kind == "numeric_value":
        if not isinstance(value, ExprValue) or value.expr.free_symbols:
            return NodeMatch(node, "mismatch", "shape_mismatch")
        assert isinstance(expected, ExprValue)
        if spec.tolerance is not None:
            return _within_tolerance(node, value, expected, spec)
        match = _from_equivalence(node, value, exprs_equivalent(value.expr, expected.expr), spec)
        # A numeric answer is a number the student states, never the
        # question's own calculation re-typed (`sin 30° + cos 60°`) — the
        # `number` form is implied for this kind (D97).
        if match.level == "exact" and not is_number_literal(value.expr):
            return NodeMatch(node, "wrong_form", match.method, ("number",))
        return match

    if spec.kind == "antiderivative":
        return _compare_antiderivative(node, value, expected)

    if spec.kind == "expression":
        if not isinstance(value, ExprValue):
            return NodeMatch(node, "mismatch", "shape_mismatch")
        assert isinstance(expected, ExprValue)
        return _from_equivalence(node, value, exprs_equivalent(value.expr, expected.expr), spec)

    if spec.kind in ("equation", "inequality"):
        if not isinstance(value, RelationValue):
            return NodeMatch(node, "mismatch", "shape_mismatch")
        assert isinstance(expected, RelationValue)
        if relation_sides_match(value, expected):
            failed = tuple(failed_forms(value, spec.forms))
            if failed:
                return NodeMatch(node, "wrong_form", "sides_match", failed)
            return NodeMatch(node, "exact", "sides_match")
        result = relations_equivalent(value, expected, domain=spec.domain)
        if result.verdict is Verdict.EQUIVALENT:
            return NodeMatch(node, "solution_equivalent", result.method)
        if result.verdict is Verdict.UNDECIDED:
            return NodeMatch(node, "undecided", result.method)
        return NodeMatch(node, "mismatch", result.method)

    # tuple / set
    ordered = spec.kind == "tuple"
    # `x = 2, x = 3` is the root set {2, 3}; `x = 2, y = 3` the pair (2, 3) (D104).
    roots = as_root_list(value, ordered=ordered)
    value = roots or value
    if not isinstance(value, SequenceValue):
        return NodeMatch(node, "mismatch", "shape_mismatch")
    if (
        not ordered
        and roots is not None  # `x = 2` states a root; `{2}` claims the whole set
        and isinstance(expected, SequenceValue)
        and 0 < len(value.items) < len(expected.items)
        and all(
            any(values_equivalent(v, e).equivalent for e in expected.items) for v in value.items
        )
    ):
        # Some of the roots, all correct (`x = 2` of {2, 3}): a true line,
        # not the finished answer (D104).
        return NodeMatch(node, "partial", "partial_roots")
    return _from_equivalence(node, value, values_equivalent(value, expected, ordered=ordered), spec)


ARBITRARY_CONSTANT = "C"


def _integral_body(value: MathValue) -> Any | None:
    """The expression of an antiderivative line: `F(x) + C`, or the
    right-hand side of `y = F(x) + C` (a differential equation's general
    solution)."""
    if isinstance(value, ExprValue):
        return value.expr
    if isinstance(value, RelationValue) and value.op == "=":
        # `y = F(x) + C` or, sides swapped, `F(x) + C = y`.
        for side, other in ((value.lhs, value.rhs), (value.rhs, value.lhs)):
            if isinstance(side, sympy.Symbol) and side not in other.free_symbols:
                return other
    return None


def _compare_antiderivative(node: StepNode, value: MathValue, expected: MathValue) -> NodeMatch:
    """An indefinite integral is right when its *derivative* is the
    integrand — `x^3/3 + C`, `(x^3 + 6)/3 + C` and `x^3/3 + 5 + C` all are
    — and it carries the arbitrary constant `C` (D106). Without `+ C` it's
    the right function in the wrong form."""
    body, target = _integral_body(value), _integral_body(expected)
    if body is None or target is None:
        return NodeMatch(node, "mismatch", "shape_mismatch")
    c = symbol(ARBITRARY_CONSTANT)
    variables = sorted(target.free_symbols - {c}, key=lambda s: s.name)
    if len(variables) != 1:
        return NodeMatch(node, "undecided", "undecided:antiderivative_variable")
    x = variables[0]
    try:
        result = exprs_equivalent(sympy.diff(exactify(body), x), sympy.diff(exactify(target), x))
    except (TypeError, ValueError, ArithmeticError, RecursionError):
        return NodeMatch(node, "undecided", "undecided:evaluation_failed")
    if result.verdict is Verdict.UNDECIDED:
        return NodeMatch(node, "undecided", result.method)
    if result.verdict is Verdict.NOT_EQUIVALENT:
        return NodeMatch(node, "mismatch", result.method)
    if c not in body.free_symbols:
        return NodeMatch(node, "wrong_form", result.method, ("plus_constant",))
    return NodeMatch(node, "exact", result.method)


def expected_text(value: MathValue) -> str:
    return value.text if isinstance(value, TextValue) else ""


def _within_tolerance(
    node: StepNode, value: ExprValue, expected: ExprValue, spec: StepCheckSpec
) -> NodeMatch:
    from studyhelp.mathexpr.equivalence import exactify

    try:
        diff = abs(float(exactify(value.expr)) - float(exactify(expected.expr)))
    except (TypeError, ValueError, ArithmeticError):
        return NodeMatch(node, "undecided", "undecided:evaluation_failed")
    assert spec.tolerance is not None
    if diff > spec.tolerance + 1e-12:
        return NodeMatch(node, "mismatch", "tolerance")
    failed = tuple(failed_forms(value, spec.forms))
    if failed:
        return NodeMatch(node, "wrong_form", "tolerance", failed)
    return NodeMatch(node, "exact", "tolerance")


def is_valid_transform(
    value: MathValue, base: MathValue, *, domain: str | None = None
) -> Equivalence:
    """Is `value` a correct next line after `base`? For expressions: equal
    as functions. For equations/inequalities: same solution set. After a
    system: implied by it; a comma list after one equation: an "or" with
    the same solutions (D104)."""
    if is_system(base):
        assert isinstance(base, SequenceValue)
        return implied_by_system(value, base)
    if isinstance(value, SequenceValue) and isinstance(base, RelationValue):
        return disjunction_equivalent(value, base, domain=domain)
    if isinstance(value, ExprValue) and isinstance(base, ExprValue):
        return exprs_equivalent(value.expr, base.expr)
    if isinstance(value, RelationValue) and isinstance(base, RelationValue):
        return relations_equivalent(value, base, domain=domain)
    return Equivalence(Verdict.NOT_EQUIVALENT, "shape_mismatch")
