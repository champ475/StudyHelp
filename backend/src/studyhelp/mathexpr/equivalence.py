"""Three-valued mathematical equivalence: EQUIVALENT / NOT_EQUIVALENT /
UNDECIDED (ARCHITECTURE.md D88).

Every decision the generic verifier engine makes about a Class 6–12 step
comes from here, so the strategy is deliberately conservative:

1. **Numeric probing first.** Substitute seeded random rational points for
   the free symbols and compare at 40 significant digits. One clear
   disagreement is a counterexample, so NOT_EQUIVALENT is decisive.
   Agreement on every usable point is strong evidence of equivalence
   (method `numeric`).
2. **Bounded symbolic confirmation.** `expand`/`cancel`/`trigsimp` only,
   never an open-ended `simplify()` that can hang on adversarial input. A
   zero difference upgrades the method to `symbolic`.
3. **UNDECIDED** when too few probe points are usable (domain problems) or
   a solver gives up. The verifier maps UNDECIDED to a passthrough — D2's
   bias toward false negatives, never a wrong "you're wrong".

Points are drawn from a fixed-seed RNG so a verdict is reproducible.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import sympy

from studyhelp.mathexpr.values import (
    ExprValue,
    FactValue,
    MathValue,
    RelationValue,
    SequenceValue,
    TextValue,
)

_PROBE_DPS = 40
_PROBE_POINTS = 8
_MIN_USABLE_POINTS = 3
_MAX_PROBE_ATTEMPTS = 24
_REL_TOLERANCE = sympy.Float("1e-25", _PROBE_DPS)
_SEED = 1729


class Verdict(StrEnum):
    EQUIVALENT = "equivalent"
    NOT_EQUIVALENT = "not_equivalent"
    UNDECIDED = "undecided"


@dataclass(frozen=True)
class Equivalence:
    verdict: Verdict
    method: str

    @property
    def equivalent(self) -> bool:
        return self.verdict is Verdict.EQUIVALENT

    @property
    def decided(self) -> bool:
        return self.verdict is not Verdict.UNDECIDED


_EQ_NUMERIC = Equivalence(Verdict.EQUIVALENT, "numeric")
_EQ_SYMBOLIC = Equivalence(Verdict.EQUIVALENT, "symbolic")
_NOT_NUMERIC = Equivalence(Verdict.NOT_EQUIVALENT, "numeric_counterexample")


def exactify(expr: Any) -> Any:
    """Evaluate an unevaluated tree and replace decimal `Float`s with the
    exact `Rational` their digits denote, so symbolic solving never works
    on binary floating point."""
    if hasattr(expr, "doit"):
        from studyhelp.mathexpr.calculus import evaluate

        # ∫ / lim / Σ evaluate in a time-boxed worker (D108); a timeout is
        # a ValueError, which every caller maps to "undecided".
        evaluated = evaluate(expr)
    else:
        evaluated = sympy.sympify(expr)
    floats = evaluated.atoms(sympy.Float)
    if floats:
        evaluated = evaluated.xreplace({f: sympy.Rational(str(f)) for f in floats})
    return evaluated


def _sorted_symbols(*exprs: Any) -> list[Any]:
    symbols: set[Any] = set()
    for expr in exprs:
        symbols |= expr.free_symbols
    return sorted(symbols, key=lambda s: s.name)


def _probe_points(symbols: list[Any]) -> list[dict[Any, Any]]:
    rng = random.Random(_SEED)
    points = []
    for _ in range(_MAX_PROBE_ATTEMPTS):
        points.append(
            {s: sympy.Rational(rng.randint(-3000, 3000), rng.randint(311, 997)) for s in symbols}
        )
    return points


def _evaluate(expr: Any, point: dict[Any, Any]) -> Any | None:
    try:
        value = expr.xreplace(point) if point else expr
        if isinstance(value, sympy.Rational):
            return value  # exact: compared exactly in `_close`
        numeric = sympy.N(value, _PROBE_DPS)
    except (TypeError, ValueError, ZeroDivisionError, ArithmeticError, RecursionError):
        return None
    if numeric.has(sympy.zoo, sympy.nan, sympy.oo, -sympy.oo):
        return None
    if not numeric.is_number:
        return None
    return numeric


def _close(a: Any, b: Any) -> bool:
    if isinstance(a, sympy.Rational) and isinstance(b, sympy.Rational):
        # Exact values compare exactly: a relative tolerance would call
        # 5^36 + 1 equal to 5^36 (found by the D109 calibration run).
        return bool(a == b)
    diff = abs(sympy.N(a - b, _PROBE_DPS))
    scale = max(sympy.Integer(1), abs(a), abs(b))
    return bool(diff <= _REL_TOLERANCE * scale)


def _numeric_compare(a: Any, b: Any) -> Verdict:
    symbols = _sorted_symbols(a, b)
    if not symbols:
        va, vb = _evaluate(a, {}), _evaluate(b, {})
        if va is None or vb is None:
            return Verdict.UNDECIDED
        return Verdict.EQUIVALENT if _close(va, vb) else Verdict.NOT_EQUIVALENT
    usable = 0
    for point in _probe_points(symbols):
        va, vb = _evaluate(a, point), _evaluate(b, point)
        if va is None and vb is None:
            continue
        if (va is None) != (vb is None):
            # Defined for one side only at this point — a domain
            # difference, not a value difference. Don't count it either
            # way (`x/x` vs `1`).
            continue
        if not _close(va, vb):
            return Verdict.NOT_EQUIVALENT
        usable += 1
        if usable >= _PROBE_POINTS:
            break
    return Verdict.EQUIVALENT if usable >= _MIN_USABLE_POINTS else Verdict.UNDECIDED


def _symbolic_zero(diff: Any) -> bool:
    try:
        candidate = sympy.expand(diff)
        if candidate == 0:
            return True
        candidate = sympy.cancel(candidate)
        if candidate == 0:
            return True
        if candidate.has(sympy.sin, sympy.cos, sympy.tan, sympy.cot, sympy.sec, sympy.csc):
            return bool(sympy.trigsimp(candidate) == 0)
    except (TypeError, ValueError, ArithmeticError, RecursionError, NotImplementedError):
        return False
    return False


def exprs_equivalent(a: Any, b: Any) -> Equivalence:
    """Are two expressions equal as functions of their free symbols?"""
    try:
        exact_a, exact_b = exactify(a), exactify(b)
    except (TypeError, ValueError, ZeroDivisionError, ArithmeticError, RecursionError):
        return Equivalence(Verdict.UNDECIDED, "undecided:evaluation_failed")
    if exact_a == exact_b:
        return _EQ_SYMBOLIC
    verdict = _numeric_compare(exact_a, exact_b)
    if verdict is Verdict.NOT_EQUIVALENT:
        return _NOT_NUMERIC
    if verdict is Verdict.UNDECIDED:
        if _symbolic_zero(exact_a - exact_b):
            return _EQ_SYMBOLIC
        return Equivalence(Verdict.UNDECIDED, "undecided:domain")
    if _symbolic_zero(exact_a - exact_b):
        return _EQ_SYMBOLIC
    return _EQ_NUMERIC


# --- relations --------------------------------------------------------------

_FLIP = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "=": "=", "!=": "!="}


def _normalized(rel: RelationValue) -> tuple[Any, str]:
    """`lhs op rhs` as `d op' 0` with `op'` in {=, !=, <, <=}."""
    d = exactify(rel.lhs) - exactify(rel.rhs)
    if rel.op in (">", ">="):
        return -d, _FLIP[rel.op]
    return d, rel.op


def _is_linear(d: Any, symbols: list[Any]) -> bool:
    """`d` is a polynomial of total degree exactly 1 in `symbols`."""
    try:
        poly = sympy.Poly(sympy.expand(d), *symbols)
    except (sympy.PolynomialError, sympy.GeneratorsNeeded, TypeError, ValueError):
        return False
    return bool(poly.total_degree() == 1)


def _linear_proportional(d1: Any, d2: Any, symbols: list[Any]) -> bool:
    p1 = sympy.Poly(sympy.expand(d1), *symbols)
    p2 = sympy.Poly(sympy.expand(d2), *symbols)
    monomials = [(0,) * len(symbols)] + [
        tuple(1 if j == i else 0 for j in range(len(symbols))) for i in range(len(symbols))
    ]
    v1 = [p1.coeff_monomial(m) for m in monomials]
    v2 = [p2.coeff_monomial(m) for m in monomials]
    return all(
        sympy.simplify(a * d - b * c) == 0
        for a, b in zip(v1, v2, strict=True)
        for c, d in zip(v1, v2, strict=True)
    )


def _proportional(d1: Any, d2: Any) -> sympy.Expr | None:
    """If `d1 == k * d2` for a constant `k != 0`, return `k` (numerically
    probed, then confirmed symbolically where possible)."""
    symbols = _sorted_symbols(d1, d2)
    ratio: Any = None
    usable = 0
    for point in _probe_points(symbols) if symbols else [{}]:
        v1, v2 = _evaluate(d1, point), _evaluate(d2, point)
        if v1 is None or v2 is None:
            continue
        if abs(v2) <= _REL_TOLERANCE:
            if abs(v1) <= _REL_TOLERANCE:
                continue
            return None
        current = v1 / v2
        if ratio is None:
            ratio = current
        elif not _close(ratio, current):
            return None
        usable += 1
        if usable >= _PROBE_POINTS:
            break
    if ratio is None or (symbols and usable < _MIN_USABLE_POINTS):
        return None
    if abs(ratio) <= _REL_TOLERANCE:
        return None
    return sympy.nsimplify(ratio, rational=True)


DOMAINS: dict[str, Any] = {
    "real": sympy.S.Reals,
    "positive": sympy.Interval.open(0, sympy.oo),
    "nonnegative": sympy.Interval(0, sympy.oo),
}
"""Where the unknown lives. `positive` is for lengths, counts and rates:
there `c² = 100` and `c = 10` have the same solutions (D101)."""


def _solution_set(d: Any, op: str, var: Any, domain: Any = sympy.S.Reals) -> Any | None:
    try:
        if op == "=":
            result = sympy.solveset(sympy.Eq(d, 0), var, domain=domain)
        elif op == "!=":
            result = sympy.solveset(sympy.Ne(d, 0), var, domain=domain)
        elif op == "<":
            result = sympy.solveset(sympy.Lt(d, 0), var, domain=domain)
        else:
            result = sympy.solveset(sympy.Le(d, 0), var, domain=domain)
    except (NotImplementedError, TypeError, ValueError, ArithmeticError, RecursionError):
        return None
    if isinstance(result, sympy.ConditionSet):
        return None
    return result


def _sets_equal(s1: Any, s2: Any) -> Verdict:
    if s1 == s2:
        return Verdict.EQUIVALENT
    if isinstance(s1, sympy.FiniteSet) and isinstance(s2, sympy.FiniteSet):
        if len(s1) != len(s2):
            return Verdict.NOT_EQUIVALENT
        remaining = list(s2)
        for element in s1:
            match = next((o for o in remaining if exprs_equivalent(element, o).equivalent), None)
            if match is None:
                return Verdict.NOT_EQUIVALENT
            remaining.remove(match)
        return Verdict.EQUIVALENT
    try:
        difference = sympy.Union(sympy.Complement(s1, s2), sympy.Complement(s2, s1))
    except (TypeError, ValueError, NotImplementedError):
        return Verdict.UNDECIDED
    if difference == sympy.S.EmptySet:
        return Verdict.EQUIVALENT
    if isinstance(difference, sympy.FiniteSet | sympy.Interval | sympy.Union):
        return Verdict.NOT_EQUIVALENT
    return Verdict.UNDECIDED


def relations_equivalent(
    a: RelationValue, b: RelationValue, *, domain: str | None = None
) -> Equivalence:
    """Same solution set (over `domain`, default the reals). A valid
    algebraic transform of an equation/inequality is exactly a
    solution-set-preserving one."""
    domain_set = DOMAINS[domain or "real"]
    try:
        d1, op1 = _normalized(a)
        d2, op2 = _normalized(b)
    except (TypeError, ValueError, ZeroDivisionError, ArithmeticError, RecursionError):
        return Equivalence(Verdict.UNDECIDED, "undecided:evaluation_failed")
    if op1 == op2:
        # Fast path: `d1 = k * d2`. Any nonzero k preserves an equation's
        # solution set; only a positive k preserves an inequality's.
        k = _proportional(d1, d2)
        if k is not None and (op1 in ("=", "!=") or k > 0):
            return Equivalence(Verdict.EQUIVALENT, "proportional")

    symbols = _sorted_symbols(d1, d2)
    if len(symbols) == 0:
        truth1 = _truth(d1, op1)
        truth2 = _truth(d2, op2)
        if truth1 is None or truth2 is None:
            return Equivalence(Verdict.UNDECIDED, "undecided:constant_relation")
        return Equivalence(
            Verdict.EQUIVALENT if truth1 == truth2 else Verdict.NOT_EQUIVALENT,
            "constant_relation",
        )
    if len(symbols) > 1:
        # Two *linear* equations (Class 9 "Two Variables, One Line") have
        # the same solution set — the same line — exactly when their
        # coefficient vectors are proportional; decided exactly (D103).
        if op1 == op2 == "=" and _is_linear(d1, symbols) and _is_linear(d2, symbols):
            same = _linear_proportional(d1, d2, symbols)
            return Equivalence(
                Verdict.EQUIVALENT if same else Verdict.NOT_EQUIVALENT, "linear_coefficients"
            )
        return Equivalence(Verdict.UNDECIDED, "undecided:multivariate")
    var = symbols[0]
    s1 = _solution_set(d1, op1, var, domain_set)
    s2 = _solution_set(d2, op2, var, domain_set)
    if s1 is None or s2 is None:
        return Equivalence(Verdict.UNDECIDED, "undecided:solver")
    verdict = _sets_equal(s1, s2)
    method = "solution_set" if verdict is not Verdict.UNDECIDED else "undecided:set_compare"
    return Equivalence(verdict, method)


def _truth(d: Any, op: str) -> bool | None:
    value = _evaluate(d, {})
    if value is None:
        return None
    zero = bool(abs(value) <= _REL_TOLERANCE)
    if op == "=":
        return zero
    if op == "!=":
        return not zero
    if op == "<":
        return bool(value < 0) and not zero
    return bool(value < 0) or zero


def relation_sides_match(a: RelationValue, b: RelationValue) -> bool:
    """Literal-level match of two relations: each side equivalent to the
    corresponding side (or both swapped, with the operator flipped). Used
    to decide whether a line *is* an authored milestone, as opposed to a
    merely solution-equivalent intermediate line (`2x = 7` vs `x = 7/2`)."""
    if a.op == b.op and _sides_equivalent(a.lhs, b.lhs) and _sides_equivalent(a.rhs, b.rhs):
        return True
    return bool(
        _FLIP[a.op] == b.op and _sides_equivalent(a.lhs, b.rhs) and _sides_equivalent(a.rhs, b.lhs)
    )


def _sides_equivalent(x: Any, y: Any) -> bool:
    return exprs_equivalent(x, y).equivalent


# --- dispatch over MathValue -------------------------------------------------


def _normalize_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def values_equivalent(a: MathValue, b: MathValue, *, ordered: bool = True) -> Equivalence:
    if isinstance(a, FactValue) or isinstance(b, FactValue):
        from studyhelp.mathexpr.geometry import statements_equivalent

        same = statements_equivalent(a, b)
        return Equivalence(Verdict.EQUIVALENT if same else Verdict.NOT_EQUIVALENT, "geometry")
    if isinstance(a, ExprValue) and isinstance(b, ExprValue):
        return exprs_equivalent(a.expr, b.expr)
    if isinstance(a, RelationValue) and isinstance(b, RelationValue):
        return relations_equivalent(a, b)
    if isinstance(a, TextValue) and isinstance(b, TextValue):
        same = _normalize_text(a.text) == _normalize_text(b.text)
        return Equivalence(Verdict.EQUIVALENT if same else Verdict.NOT_EQUIVALENT, "text")
    if isinstance(a, SequenceValue) and isinstance(b, SequenceValue):
        return _sequences_equivalent(a, b, ordered=ordered)
    return Equivalence(Verdict.NOT_EQUIVALENT, "shape_mismatch")


def _sequences_equivalent(a: SequenceValue, b: SequenceValue, *, ordered: bool) -> Equivalence:
    if len(a.items) != len(b.items):
        return Equivalence(Verdict.NOT_EQUIVALENT, "length_mismatch")
    undecided = False
    if ordered:
        for x, y in zip(a.items, b.items, strict=True):
            result = values_equivalent(x, y, ordered=True)
            if result.verdict is Verdict.NOT_EQUIVALENT:
                return Equivalence(Verdict.NOT_EQUIVALENT, "sequence_element")
            undecided = undecided or not result.decided
    else:
        remaining = list(b.items)
        for x in a.items:
            match = None
            for y in remaining:
                result = values_equivalent(x, y, ordered=True)
                if result.equivalent:
                    match = y
                    break
                undecided = undecided or not result.decided
            if match is None:
                if undecided:
                    return Equivalence(Verdict.UNDECIDED, "undecided:sequence_element")
                return Equivalence(Verdict.NOT_EQUIVALENT, "sequence_element")
            remaining.remove(match)
    if undecided:
        return Equivalence(Verdict.UNDECIDED, "undecided:sequence_element")
    return Equivalence(Verdict.EQUIVALENT, "sequence")
