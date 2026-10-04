"""Typed math values every grade-agnostic layer (verifier engine, malrule
engine, leakage filter v2) works with, instead of per-topic field dicts.

A student's step line is one of:

- `ExprValue` — a bare expression (`2x + 6`, `7/2`, `sqrt(8)`)
- `RelationValue` — an equation or inequality (`2x + 3 = 7`, `x <= 4`)
- `SequenceValue` — a comma list, tuple or set (`2, 3, 5`, `(1, -2)`, `{1, 2}`)
- `TextValue` — a short word answer (`acute`, `yes`) — the light-check family
- `FactValue` — a geometric fact for structured proofs (`AB ∥ CD`,
  `△ABC ≅ △CDA`) — `mathexpr/geometry.py` (D102)

Expressions are held as *unevaluated* sympy trees (`evaluate=False`) so the
literal form the student wrote survives — `4/6` stays `4/6`, `3x - x` stays
two terms — which is what form constraints (`mathexpr/forms.py`) need to
tell "equivalent" apart from "in the required form" (ARCHITECTURE.md D88).
Evaluation happens only inside `mathexpr/equivalence.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import sympy

RelationOp = Literal["=", "!=", "<", "<=", ">", ">="]
FactKind = Literal["parallel", "perpendicular", "congruent", "similar"]
SequenceBracket = Literal["none", "paren", "brace", "bracket"]


@dataclass(frozen=True)
class ExprValue:
    expr: Any  # sympy.Expr (sympy is untyped under mypy)


@dataclass(frozen=True)
class RelationValue:
    lhs: Any
    op: RelationOp
    rhs: Any


@dataclass(frozen=True)
class SequenceValue:
    items: tuple[MathValue, ...]
    bracket: SequenceBracket = "none"
    """`paren` = an ordered tuple / coordinate pair, `brace` = a set,
    `none` = a bare comma list. Whether order matters for a comparison is
    decided by the step's check spec, not by the bracket alone."""


@dataclass(frozen=True)
class TextValue:
    text: str


@dataclass(frozen=True)
class FactValue:
    """A geometric fact between two figures (ARCHITECTURE.md D102): lines
    (`AB ∥ CD`, `AB ⊥ CD`) or triangles (`△ABC ≅ △DEF`, `△ABC ~ △DEF`).
    Sides are sympy trees — a segment is the product of its two point
    symbols, a triangle is `Triangle(A, B, C)` (`mathexpr/geometry.py`)."""

    kind: FactKind
    lhs: Any
    rhs: Any


MathValue = ExprValue | RelationValue | SequenceValue | TextValue | FactValue

# Every symbol is created real-valued, in every parser, so `x` from a
# student's MathJSON and `x` from an authored milestone are the *same*
# sympy Symbol (Symbol("x") != Symbol("x", real=True)).
_SYMBOL_CACHE: dict[str, Any] = {}


def symbol(name: str) -> Any:
    cached = _SYMBOL_CACHE.get(name)
    if cached is None:
        cached = sympy.Symbol(name, real=True)
        _SYMBOL_CACHE[name] = cached
    return cached


def free_symbol_names(value: MathValue) -> set[str]:
    if isinstance(value, ExprValue):
        return {s.name for s in value.expr.free_symbols}
    if isinstance(value, RelationValue | FactValue):
        return {s.name for s in (value.lhs.free_symbols | value.rhs.free_symbols)}
    if isinstance(value, SequenceValue):
        names: set[str] = set()
        for item in value.items:
            names |= free_symbol_names(item)
        return names
    return set()


def is_numeric(value: MathValue) -> bool:
    return isinstance(value, ExprValue) and not value.expr.free_symbols
