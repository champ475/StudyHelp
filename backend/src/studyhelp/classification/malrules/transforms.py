"""The malrule transform library (ARCHITECTURE.md D92): each named
transform takes the line the student was transforming (`base`) and the
correct milestone (`correct`) and returns the line(s) a *specific*
systematic misconception would produce. A student's wrong line that is
equivalent to one of those candidates is that malrule, deterministically.

This is the Class 6–12 generalisation of D4's buggy-rule library, in the
malrule tradition the literature names: Matz (1982), Sleeman (1984),
Payne & Squibb (1990). A malrule is a wrong *rewrite*, so one transform
covers every problem in every chapter where that rewrite applies — unlike
Class 5's per-step-type field predicates (`rule_matcher.py`), which can't
see the previous line at all (D47's documented limitation).

Transforms are plain, reviewable Python functions registered by name —
the fixture JSON names a transform, it never contains code (D24: no
formula-string evaluation). Every transform must be total: on input it
doesn't apply to, it returns `[]`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import sympy

from studyhelp.mathexpr import builders
from studyhelp.mathexpr.equivalence import exactify
from studyhelp.mathexpr.values import ExprValue, MathValue, RelationValue


@dataclass(frozen=True)
class MalruleContext:
    base: MathValue | None
    correct: MathValue


Transform = Callable[[MalruleContext], list[MathValue]]
TRANSFORMS: dict[str, Transform] = {}


def transform(name: str) -> Callable[[Transform], Transform]:
    def register(func: Transform) -> Transform:
        TRANSFORMS[name] = func
        return func

    return register


def _solved(value: MathValue) -> tuple[Any, Any] | None:
    """`(symbol, value_expr)` for a solved relation `x = v`."""
    if isinstance(value, RelationValue) and value.op == "=":
        for side, other in ((value.lhs, value.rhs), (value.rhs, value.lhs)):
            if isinstance(side, sympy.Symbol) and side not in other.free_symbols:
                return side, other
    return None


def _terms(expr: Any) -> list[Any]:
    return list(expr.args) if isinstance(expr, sympy.Add) else [expr]


def _rewrite_everywhere(value: MathValue, rewrite: Callable[[Any], Any | None]) -> list[MathValue]:
    """Apply `rewrite` to each matching subtree of `value` (one at a time)
    and return each resulting whole value."""

    def variants(expr: Any) -> list[Any]:
        out: list[Any] = []
        replaced = rewrite(expr)
        if replaced is not None:
            out.append(replaced)
        if isinstance(expr, sympy.Basic) and expr.args:
            for index, arg in enumerate(expr.args):
                for new_arg in variants(arg):
                    args = list(expr.args)
                    args[index] = new_arg
                    try:
                        out.append(expr.func(*args, evaluate=False))
                    except TypeError:
                        out.append(expr.func(*args))
        return out

    if isinstance(value, ExprValue):
        return [ExprValue(v) for v in variants(value.expr)]
    if isinstance(value, RelationValue):
        results: list[MathValue] = [
            RelationValue(v, value.op, value.rhs) for v in variants(value.lhs)
        ]
        results += [RelationValue(value.lhs, value.op, v) for v in variants(value.rhs)]
        return results
    return []


# --- answer-level malrules -------------------------------------------------


@transform("answer_sign_flip")
def _answer_sign_flip(ctx: MalruleContext) -> list[MathValue]:
    """Right magnitude, wrong sign: x = -v instead of x = v (sign errors on
    transposition or with negative coefficients — Booth 1984)."""
    solved = _solved(ctx.correct)
    if solved is not None:
        symbol, value = solved
        if exactify(value) != 0:
            return [RelationValue(symbol, "=", builders.neg(value))]
    if isinstance(ctx.correct, ExprValue) and exactify(ctx.correct.expr) != 0:
        return [ExprValue(builders.neg(ctx.correct.expr))]
    return []


@transform("answer_reciprocal")
def _answer_reciprocal(ctx: MalruleContext) -> list[MathValue]:
    """Divides the wrong way round: from 2x = 7 writes x = 2/7."""
    solved = _solved(ctx.correct)
    if solved is not None:
        symbol, value = solved
        if exactify(value) not in (0, 1, -1):
            return [RelationValue(symbol, "=", builders.div(sympy.Integer(1), value))]
    return []


# --- equation-solving malrules ---------------------------------------------------


@transform("transpose_without_sign_change")
def _transpose_without_sign_change(ctx: MalruleContext) -> list[MathValue]:
    """ "Change side, change sign" not applied: from 2x + 3 = 7 the student
    writes 2x = 7 + 3 (Kieran 1992; Booth 1984). For every constant term
    moved across, the wrong line keeps its sign."""
    base = ctx.base
    if not isinstance(base, RelationValue) or base.op != "=":
        return []
    out: list[MathValue] = []
    for side_name in ("lhs", "rhs"):
        side = getattr(base, side_name)
        other = base.rhs if side_name == "lhs" else base.lhs
        terms = _terms(side)
        if len(terms) < 2:
            continue
        for term in terms:
            if term.free_symbols:
                continue
            remaining = [t for t in terms if t is not term]
            kept = remaining[0] if len(remaining) == 1 else builders.add(*remaining)
            moved = builders.add(other, term)  # sign NOT changed
            if side_name == "lhs":
                out.append(RelationValue(kept, "=", moved))
            else:
                out.append(RelationValue(moved, "=", kept))
    return out


@transform("divide_one_side_only_term")
def _divide_one_term_only(ctx: MalruleContext) -> list[MathValue]:
    """Divides only the variable term, not the whole side: from 2x + 3 = 7
    writes x + 3 = 7/2 (Sleeman 1984's partial-operation errors)."""
    base = ctx.base
    if not isinstance(base, RelationValue) or base.op != "=":
        return []
    out: list[MathValue] = []
    terms = _terms(base.lhs)
    for index, term in enumerate(terms):
        if not term.free_symbols:
            continue
        coeff, rest = exactify(term).as_coeff_Mul()
        if coeff in (0, 1, -1) or not rest.free_symbols:
            continue
        new_terms = list(terms)
        new_terms[index] = rest
        lhs = new_terms[0] if len(new_terms) == 1 else builders.add(*new_terms)
        out.append(RelationValue(lhs, "=", builders.div(base.rhs, coeff)))
    return out


@transform("inequality_no_flip")
def _inequality_no_flip(ctx: MalruleContext) -> list[MathValue]:
    """Divides an inequality by a negative number without reversing it:
    from -2x < 6 writes x < -3 (Tsamir & Bazzini 2004)."""
    solved_op = {"<": "<", "<=": "<=", ">": ">", ">=": ">="}
    base = ctx.base
    if not isinstance(base, RelationValue) or base.op not in solved_op:
        return []
    lhs = exactify(base.lhs)
    symbols = lhs.free_symbols
    if len(symbols) != 1 or exactify(base.rhs).free_symbols:
        return []
    (var,) = symbols
    poly = sympy.Poly(lhs, var) if lhs.is_polynomial(var) else None
    if poly is None or poly.degree() != 1:
        return []
    k, c = poly.all_coeffs()
    if k >= 0:
        return []
    bound = (exactify(base.rhs) - c) / k
    return [RelationValue(var, base.op, bound)]


# --- expression-rewrite malrules -------------------------------------------------


@transform("distribute_first_term_only")
def _distribute_first_term_only(ctx: MalruleContext) -> list[MathValue]:
    """a(b + c) → ab + c: the multiplier reaches only the first term
    (Booth 1984; Matz 1982)."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if not isinstance(expr, sympy.Mul):
            return None
        sums = [a for a in expr.args if isinstance(a, sympy.Add)]
        if len(sums) != 1:
            return None
        multiplier = [a for a in expr.args if a is not sums[0]]
        if multiplier == [sympy.Integer(-1)]:
            # A bare minus sign is the more specific ALG5 malrule
            # (`distribute_sign_first_term_only`) — don't claim it here.
            return None
        first, *rest = sums[0].args
        if not rest:
            return None
        return builders.add(builders.mul(*multiplier, first), *rest)

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("distribute_sign_first_term_only")
def _distribute_sign_first_term_only(ctx: MalruleContext) -> list[MathValue]:
    """-(a + b) → -a + b: the minus sign reaches only the first term."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if (
            isinstance(expr, sympy.Mul)
            and len(expr.args) == 2
            and expr.args[0] == -1
            and isinstance(expr.args[1], sympy.Add)
        ):
            first, *rest = expr.args[1].args
            return builders.add(builders.neg(first), *rest)
        return None

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("square_of_sum_as_sum_of_squares")
def _square_of_sum(ctx: MalruleContext) -> list[MathValue]:
    """(a + b)² → a² + b²: linearity overgeneralised to powers — Matz's
    (1982) canonical malrule."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if (
            isinstance(expr, sympy.Pow)
            and isinstance(expr.base, sympy.Add)
            and expr.exp.is_Integer
            and expr.exp > 1
        ):
            return builders.add(*(builders.power(t, expr.exp) for t in expr.base.args))
        return None

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("sqrt_of_sum_as_sum_of_sqrts")
def _sqrt_of_sum(ctx: MalruleContext) -> list[MathValue]:
    """√(a + b) → √a + √b — the same linearity overgeneralisation."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if (
            isinstance(expr, sympy.Pow)
            and expr.exp == sympy.Rational(1, 2)
            and isinstance(expr.base, sympy.Add)
        ):
            return builders.add(*(builders.sqrt(t) for t in expr.base.args))
        return None

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("add_fractions_across")
def _add_fractions_across(ctx: MalruleContext) -> list[MathValue]:
    """a/b + c/d → (a + c)/(b + d) — the fraction "freshman's dream" that
    persists from primary into algebraic fractions (Class 5's F2, D45)."""
    if ctx.base is None:
        return []

    def as_fraction(term: Any) -> tuple[Any, Any] | None:
        if isinstance(term, sympy.Mul):
            dens = [a.base for a in term.args if isinstance(a, sympy.Pow) and a.exp == -1]
            nums = [a for a in term.args if not (isinstance(a, sympy.Pow) and a.exp == -1)]
            if len(dens) == 1:
                num = nums[0] if len(nums) == 1 else builders.mul(*nums) if nums else 1
                return num, dens[0]
        return None

    def rewrite(expr: Any) -> Any | None:
        if not isinstance(expr, sympy.Add) or len(expr.args) != 2:
            return None
        parts = [as_fraction(t) for t in expr.args]
        if any(p is None for p in parts):
            return None
        (a, b), (c, d) = parts  # type: ignore[misc]
        return builders.div(builders.add(a, c), builders.add(b, d))

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("exponents_multiplied_not_added")
def _exponents_multiplied(ctx: MalruleContext) -> list[MathValue]:
    """x^a · x^b → x^(ab) instead of x^(a+b) (Class 8 "Power Play")."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if not isinstance(expr, sympy.Mul):
            return None
        powers = [a for a in expr.args if isinstance(a, sympy.Pow) and a.exp.is_number]
        for i, p in enumerate(powers):
            for q in powers[i + 1 :]:
                if p.base == q.base:
                    others = [a for a in expr.args if a is not p and a is not q]
                    merged = builders.power(p.base, builders.mul(p.exp, q.exp))
                    return builders.mul(*others, merged) if others else merged
        return None

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("power_of_power_added")
def _power_of_power_added(ctx: MalruleContext) -> list[MathValue]:
    """(x^a)^b → x^(a+b) instead of x^(ab): the product law's "add the
    exponents" applied to a power of a power (Class 8 "Power Play")."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if (
            isinstance(expr, sympy.Pow)
            and isinstance(expr.base, sympy.Pow)
            and expr.exp.is_number
            and expr.base.exp.is_number
        ):
            return builders.power(expr.base.base, builders.add(expr.base.exp, expr.exp))
        return None

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("subtract_negative_as_subtract")
def _subtract_negative_as_subtract(ctx: MalruleContext) -> list[MathValue]:
    """`a − (−b)` → `a − b`: subtracting a negative treated as subtracting
    the number (Class 6 "The Other Side of Zero", Class 7 Operations with
    Integers; Vlassis 2004)."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if (
            isinstance(expr, sympy.Mul)
            and len(expr.args) == 2
            and expr.args[0] == -1
            and isinstance(expr.args[1], sympy.Number)
            and expr.args[1] < 0
        ):
            return expr.args[1]
        return None

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("add_negative_ignore_sign")
def _add_negative_ignore_sign(ctx: MalruleContext) -> list[MathValue]:
    """`a + (−b)` computed as `a + b`: the negative sign is dropped
    (number-line direction not yet internalised)."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if isinstance(expr, sympy.Add):
            terms = list(expr.args)
            if any(isinstance(t, sympy.Number) and t < 0 for t in terms):
                return builders.add(*(abs(t) if isinstance(t, sympy.Number) else t for t in terms))
        return None

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("divide_fractions_without_reciprocal")
def _divide_fractions_without_reciprocal(ctx: MalruleContext) -> list[MathValue]:
    """`a/b ÷ c/d` computed as `a/b × c/d`: the divisor isn't flipped
    (Class 7 Working with Fractions)."""
    if ctx.base is None:
        return []

    def rewrite(expr: Any) -> Any | None:
        if (
            isinstance(expr, sympy.Pow)
            and expr.exp == -1
            and not isinstance(expr.base, sympy.Integer)
        ):
            return expr.base
        return None

    return _rewrite_everywhere(ctx.base, rewrite)


@transform("divide_fractions_flip_dividend")
def _divide_fractions_flip_dividend(ctx: MalruleContext) -> list[MathValue]:
    """`a/b ÷ c/d` computed as `b/a × c/d`: the wrong fraction is flipped."""
    if not isinstance(ctx.base, ExprValue):
        return []
    expr = ctx.base.expr
    if not isinstance(expr, sympy.Mul) or len(expr.args) != 2:
        return []
    dividend, divisor = expr.args
    if not (isinstance(divisor, sympy.Pow) and divisor.exp == -1):
        return []
    return [ExprValue(builders.mul(builders.power(dividend, sympy.Integer(-1)), divisor.base))]
