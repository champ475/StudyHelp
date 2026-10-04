"""Lines that relate to more than one equation (ARCHITECTURE.md D104):

- a **system** — `2x + y = 7, x - y = -1` as a problem's start (Class 10
  "Pair of Linear Equations"): a comma means *and*. A student line is a
  valid step when the system implies it. For two independent linear
  equations in two unknowns that is exact: a linear equation is implied
  exactly when the unique solution satisfies it (every line through that
  point is a combination of the two equations).
- a **disjunction** — `x - 2 = 0, x - 3 = 0` after factorising a quadratic
  (Class 10 "Quadratic Equations"): a comma list written after a *single*
  equation means *or*, and is a valid step when the union of its solution
  sets is the equation's solution set.
- a **root list** — `x = 2, x = 3` (or one `x = 3`) as the answer to "find
  the roots", read as the set `{2, 3}`; `x = 2, y = 3` as the tuple
  `(2, 3)` (unknowns in alphabetical order).
"""

from __future__ import annotations

from typing import Any

import sympy

from studyhelp.mathexpr.equivalence import (
    DOMAINS,
    Equivalence,
    Verdict,
    _normalized,
    _sets_equal,
    _solution_set,
    _sorted_symbols,
)
from studyhelp.mathexpr.values import ExprValue, MathValue, RelationValue, SequenceValue


def is_system(value: MathValue) -> bool:
    return (
        isinstance(value, SequenceValue)
        and len(value.items) >= 2
        and all(isinstance(i, RelationValue) and i.op == "=" for i in value.items)
    )


def _solved(rel: RelationValue) -> tuple[Any, Any] | None:
    if rel.op != "=":
        return None
    for side, other in ((rel.lhs, rel.rhs), (rel.rhs, rel.lhs)):
        if isinstance(side, sympy.Symbol) and side not in other.free_symbols:
            return side, other
    return None


def system_solution(system: SequenceValue) -> dict[Any, Any] | None:
    """The unique solution of a linear system, else None."""
    equations = [_normalized(item)[0] for item in system.items if isinstance(item, RelationValue)]
    symbols = _sorted_symbols(*equations)
    if not symbols or len(symbols) != len(equations):
        return None
    try:
        if any(sympy.Poly(eq, *symbols).total_degree() > 1 for eq in equations):
            return None
        solutions = sympy.linsolve(equations, *symbols)
    except (sympy.PolynomialError, TypeError, ValueError, ArithmeticError):
        return None
    if len(solutions) != 1:
        return None
    (point,) = tuple(solutions)
    if any(coord.free_symbols for coord in point):
        return None  # infinitely many solutions
    return dict(zip(symbols, point, strict=True))


def implied_by_system(value: MathValue, system: SequenceValue) -> Equivalence:
    point = system_solution(system)
    if point is None:
        return Equivalence(Verdict.UNDECIDED, "undecided:system")
    lines = value.items if isinstance(value, SequenceValue) else (value,)
    for line in lines:
        if not isinstance(line, RelationValue) or line.op != "=":
            return Equivalence(Verdict.NOT_EQUIVALENT, "shape_mismatch")
        d, _ = _normalized(line)
        if not d.free_symbols <= set(point):
            return Equivalence(Verdict.NOT_EQUIVALENT, "system:unknown_symbol")
        try:
            if (
                not d.free_symbols
                or sympy.Poly(d, *sorted(d.free_symbols, key=str)).total_degree() > 1
            ):
                return Equivalence(Verdict.UNDECIDED, "undecided:system_nonlinear")
            if sympy.simplify(d.subs(point)) != 0:
                return Equivalence(Verdict.NOT_EQUIVALENT, "system:not_implied")
        except (sympy.PolynomialError, TypeError, ValueError, ArithmeticError):
            return Equivalence(Verdict.UNDECIDED, "undecided:system")
    return Equivalence(Verdict.EQUIVALENT, "system:implied")


def disjunction_equivalent(
    value: SequenceValue, base: RelationValue, *, domain: str | None = None
) -> Equivalence:
    """`x - 2 = 0, x - 3 = 0` (or) against `x^2 - 5x + 6 = 0`."""
    domain_set = DOMAINS[domain or "real"]
    try:
        d_base, op_base = _normalized(base)
        parts = [_normalized(item) for item in value.items if isinstance(item, RelationValue)]
    except (TypeError, ValueError, ZeroDivisionError, ArithmeticError):
        return Equivalence(Verdict.UNDECIDED, "undecided:evaluation_failed")
    if len(parts) != len(value.items) or op_base != "=" or any(op != "=" for _, op in parts):
        return Equivalence(Verdict.NOT_EQUIVALENT, "shape_mismatch")
    symbols = _sorted_symbols(d_base, *(d for d, _ in parts))
    if len(symbols) != 1:
        return Equivalence(Verdict.UNDECIDED, "undecided:multivariate")
    var = symbols[0]
    base_set = _solution_set(d_base, "=", var, domain_set)
    union: Any = sympy.S.EmptySet
    for d, _ in parts:
        part = _solution_set(d, "=", var, domain_set)
        if part is None or base_set is None:
            return Equivalence(Verdict.UNDECIDED, "undecided:solveset")
        union = sympy.Union(union, part)
    verdict = _sets_equal(union, base_set)
    return Equivalence(verdict, "disjunction")


def as_root_list(value: MathValue, *, ordered: bool) -> SequenceValue | None:
    """`x = 2, x = 3` → `{2, 3}`; `x = 3` → `{3}`; `x = 2, y = 3` →
    `(2, 3)`. None when `value` isn't a list of solved lines."""
    items = value.items if isinstance(value, SequenceValue) else (value,)
    solved = [_solved(i) if isinstance(i, RelationValue) else None for i in items]
    if not solved or any(s is None for s in solved):
        return None
    pairs = [s for s in solved if s is not None]
    names = {sym.name for sym, _ in pairs}
    if ordered:
        if len(names) != len(pairs):
            return None
        pairs.sort(key=lambda p: p[0].name)
        return SequenceValue(items=tuple(ExprValue(v) for _, v in pairs), bracket="paren")
    if len(names) != 1:
        return None
    return SequenceValue(items=tuple(ExprValue(v) for _, v in pairs), bracket="brace")
