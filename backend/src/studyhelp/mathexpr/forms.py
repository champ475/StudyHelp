"""Form constraints: is a value not just *equivalent* to the expected one,
but written in the *required form*? (ARCHITECTURE.md D88)

`7/2`, `3.5` and `14/4` are all equivalent; only some of them satisfy a
milestone that asks for a reduced fraction. `2(x + 3)` and `2x + 6` are
equivalent; only one is "expanded", only the other is "factored". These
predicates read the *unevaluated* tree the parser built, which is why
`builders.py` never lets sympy auto-simplify a literal.

A form string is `name` or `name:arg` (e.g. `solved_for:x`). For a
relation solved for a variable (`x = 7/2`), value-level forms such as
`reduced_fraction` apply to the solved side.
"""

from __future__ import annotations

from collections.abc import Callable
from math import gcd
from typing import Any

import sympy

from studyhelp.mathexpr.builders import is_degrees
from studyhelp.mathexpr.equivalence import exactify
from studyhelp.mathexpr.values import ExprValue, MathValue, RelationValue


def _strip_negation(expr: Any) -> Any:
    if isinstance(expr, sympy.Mul) and len(expr.args) == 2 and expr.args[0] == -1:
        return expr.args[1]
    return expr


def literal_fraction(expr: Any) -> tuple[int, int] | None:
    """`(p, q)` if `expr` is literally an integer over an integer (sign
    folded into `p`), else `None`. An evaluated `Rational` is accepted too
    (authored values may be built evaluated)."""
    sign = 1
    if isinstance(expr, sympy.Mul) and len(expr.args) == 2 and expr.args[0] == -1:
        sign = -1
        expr = expr.args[1]
    if isinstance(expr, sympy.Rational) and not isinstance(expr, sympy.Integer):
        return sign * int(expr.p), int(expr.q)
    if (
        sign == -1
        and isinstance(expr, sympy.Pow)
        and expr.exp == -1
        and isinstance(expr.base, sympy.Integer)
    ):
        return -1, int(expr.base)  # `-1/2` parses as (-1)·2⁻¹
    if isinstance(expr, sympy.Mul) and len(expr.args) == 2:
        numerator, denominator = expr.args
        if (
            isinstance(numerator, sympy.Integer)
            and isinstance(denominator, sympy.Pow)
            and denominator.exp == -1
            and isinstance(denominator.base, sympy.Integer)
        ):
            p, q = int(numerator), int(denominator.base)
            if q < 0:
                p, q = -p, -q
            return sign * p, q
    return None


def _target(value: MathValue) -> Any | None:
    if isinstance(value, ExprValue):
        return value.expr
    if isinstance(value, RelationValue) and value.op == "=":
        if isinstance(value.lhs, sympy.Symbol) and value.lhs not in value.rhs.free_symbols:
            return value.rhs
        if isinstance(value.rhs, sympy.Symbol) and value.rhs not in value.lhs.free_symbols:
            return value.lhs
    return None


def _is_integer(value: MathValue, _arg: str | None) -> bool:
    return isinstance(_target(value), sympy.Integer)


def _is_reduced_fraction(value: MathValue, _arg: str | None) -> bool:
    expr = _target(value)
    if isinstance(expr, sympy.Integer):
        return True
    fraction = literal_fraction(expr) if expr is not None else None
    if fraction is None:
        return False
    p, q = fraction
    return q > 1 and p != 0 and gcd(abs(p), q) == 1


def _is_decimal(value: MathValue, _arg: str | None) -> bool:
    expr = _target(value)
    return isinstance(expr, sympy.Integer | sympy.Float)


def _is_solved_for(value: MathValue, arg: str | None) -> bool:
    """`x = 7/2`, and for inequalities `x < 4` / `4 > x` (D105)."""
    if not isinstance(value, RelationValue) or value.op == "!=" or not arg:
        return False
    for side, other in ((value.lhs, value.rhs), (value.rhs, value.lhs)):
        if isinstance(side, sympy.Symbol) and side.name == arg:
            return arg not in {s.name for s in other.free_symbols}
    return False


def _has_unexpanded_product(expr: Any) -> bool:
    for node in sympy.preorder_traversal(expr):
        if isinstance(node, sympy.Mul):
            factors = [_strip_negation(a) for a in node.args]
            non_numeric = [f for f in factors if not f.is_number]
            if any(isinstance(f, sympy.Add) for f in non_numeric):
                return True
            if any(isinstance(f, sympy.Add) and f.free_symbols for f in factors):
                return True
        if (
            isinstance(node, sympy.Pow)
            and isinstance(node.base, sympy.Add)
            and node.base.free_symbols
            and node.exp.is_Integer
            and node.exp > 1
        ):
            return True
    return False


def _expression_of(value: MathValue) -> Any | None:
    if isinstance(value, ExprValue):
        return value.expr
    if isinstance(value, RelationValue):
        return sympy.Tuple(value.lhs, value.rhs)
    return None


def _is_expanded(value: MathValue, _arg: str | None) -> bool:
    expr = _expression_of(value)
    return expr is not None and not _has_unexpanded_product(expr)


def _terms(expr: Any) -> list[Any]:
    expr = _strip_negation(expr) if not isinstance(expr, sympy.Add) else expr
    return list(expr.args) if isinstance(expr, sympy.Add) else [expr]


def _side_is_collected(expr: Any) -> bool:
    seen: set[Any] = set()
    for term in _terms(expr):
        if any(isinstance(n, sympy.Add) for n in sympy.preorder_traversal(term)):
            return False
        try:
            _coeff, rest = exactify(term).as_coeff_Mul()
        except (TypeError, ValueError, ArithmeticError):
            return False
        if rest in seen:
            return False
        seen.add(rest)
    return True


def _is_collected(value: MathValue, _arg: str | None) -> bool:
    if isinstance(value, ExprValue):
        return _side_is_collected(value.expr)
    if isinstance(value, RelationValue):
        return _side_is_collected(value.lhs) and _side_is_collected(value.rhs)
    return False


def _fractions_reduced(expr: Any) -> bool:
    for node in sympy.preorder_traversal(expr):
        fraction = literal_fraction(node)
        if fraction is not None:
            p, q = fraction
            if q == 1 or gcd(abs(p), q) != 1:
                return False
    return True


def _is_simplified(value: MathValue, arg: str | None) -> bool:
    expr = _expression_of(value)
    return (
        expr is not None
        and _is_expanded(value, arg)
        and _is_collected(value, arg)
        and _fractions_reduced(expr)
    )


def _is_factored(value: MathValue, _arg: str | None) -> bool:
    if isinstance(value, RelationValue) and value.op == "=" and (value.lhs == 0 or value.rhs == 0):
        # `(x - 2)(x - 3) = 0`: the non-zero side is factored (D104).
        expr = value.rhs if value.lhs == 0 else value.lhs
    else:
        expr = _target(value) if isinstance(value, RelationValue) else _expression_of(value)
    if expr is None:
        return False
    expr = _strip_negation(expr)
    if isinstance(expr, sympy.Pow):
        return isinstance(expr.base, sympy.Add) and bool(expr.base.free_symbols)
    if not isinstance(expr, sympy.Mul):
        return False
    non_numeric = [f for f in expr.args if not f.is_number]
    return len(non_numeric) >= 2 or any(
        isinstance(f, sympy.Add) or (isinstance(f, sympy.Pow) and isinstance(f.base, sympy.Add))
        for f in non_numeric
    )


def is_number_literal(expr: Any) -> bool:
    """A number as a student would *state* it — an integer, decimal,
    fraction or mixed number, optionally negative, or a degree count —
    never an unevaluated calculation like `sin 30° + cos 60°` or `5 - 3`
    (D97: restating the question must not count as answering it)."""
    if literal_fraction(expr) is not None:
        return True  # includes `-1/2`, parsed as (-1)·2⁻¹
    expr = _strip_negation(expr)
    if isinstance(expr, sympy.Integer | sympy.Float):
        return True
    if literal_fraction(expr) is not None:
        return True
    if (
        isinstance(expr, sympy.Add)
        and len(expr.args) == 2
        and isinstance(expr.args[0], sympy.Integer)
        and literal_fraction(expr.args[1]) is not None
    ):
        return True  # mixed number
    degrees = is_degrees(expr)
    return degrees is not None and is_number_literal(degrees)


def _is_number(value: MathValue, _arg: str | None) -> bool:
    target = _target(value)
    return target is not None and is_number_literal(target)


def _is_common_denominator(value: MathValue, _arg: str | None) -> bool:
    """`3/12 + 2/12`: a sum of literal fractions over one denominator."""
    expr = _target(value)
    if not isinstance(expr, sympy.Add) or len(expr.args) < 2:
        return False
    denominators = set()
    for term in expr.args:
        fraction = literal_fraction(term)
        if fraction is None:
            return False
        denominators.add(fraction[1])
    return len(denominators) == 1


def _is_fraction(value: MathValue, _arg: str | None) -> bool:
    """`168/6`: one integer over another, reduced or not — e.g. a mean's
    "total over count" line."""
    expr = _target(value)
    return expr is not None and literal_fraction(expr) is not None


def _is_fraction_product(value: MathValue, _arg: str | None) -> bool:
    """`1/2 × 5/3`: a product with no division *by a fraction* — the
    "multiply by the reciprocal" line of fraction division (Class 7)."""
    expr = _target(value)
    if not isinstance(expr, sympy.Mul):
        return False
    for factor in expr.args:
        if isinstance(factor, sympy.Pow) and factor.exp == -1:
            if not isinstance(factor.base, sympy.Integer):
                return False
        elif not isinstance(factor, sympy.Integer | sympy.Mul):
            return False
    return True


def _is_prime_factorization(value: MathValue, _arg: str | None) -> bool:
    """`2^3 × 3 × 5` or `2 × 2 × 2 × 3 × 5`: every factor a prime (or a
    prime to a positive integer power) — Class 6 Prime Time."""
    expr = _target(value)
    if expr is None:
        return False
    factors = list(expr.args) if isinstance(expr, sympy.Mul) else [expr]
    for factor in factors:
        base, exponent = (factor.base, factor.exp) if isinstance(factor, sympy.Pow) else (factor, 1)
        if not (isinstance(base, sympy.Integer) and sympy.isprime(int(base))):
            return False
        if not (isinstance(exponent, int | sympy.Integer) and int(exponent) >= 1):
            return False
    return True


def _is_single_power(value: MathValue, _arg: str | None) -> bool:
    """`2^11` or `a^-3`: one base (a number or a letter) to one integer
    power — the answer form of the Class 8 exponent laws ("Power Play"),
    so neither `2^5 × 2^6` nor its value 2048 counts (D101)."""
    expr = _target(value)
    return (
        isinstance(expr, sympy.Pow)
        and isinstance(expr.base, sympy.Integer | sympy.Symbol)
        and isinstance(expr.exp, sympy.Integer)
    )


def _flat_factors(expr: Any) -> list[Any]:
    if isinstance(expr, sympy.Mul):
        return [f for arg in expr.args for f in _flat_factors(arg)]
    return [expr]


def _is_simplest_exact(value: MathValue, _arg: str | None) -> bool:
    """An exact irrational answer in simplest form: a reduced number times
    one π or one √k with k square-free — `49π`, `49π/2`, `6√2`, `-3√5/2`
    (D103). `7 × 7 × π`, `π × 7²`, `√72` and `2√18` are not."""
    expr = _target(value)
    if expr is None or is_degrees(expr) is not None:
        return False  # `18°` is not a radian measure in simplest form (D105)
    if is_number_literal(expr):
        return True
    numerator: list[int] = []
    denominator: list[int] = []
    irrational: list[Any] = []
    for factor in _flat_factors(expr):
        if isinstance(factor, sympy.Integer):
            numerator.append(abs(int(factor)))
        elif (
            isinstance(factor, sympy.Pow)
            and factor.exp == -1
            and isinstance(factor.base, sympy.Integer)
        ):
            denominator.append(abs(int(factor.base)))
        elif isinstance(factor, sympy.Rational):
            numerator.append(abs(int(factor.p)))
            denominator.append(int(factor.q))
        else:
            irrational.append(factor)
    numerator = [n for n in numerator if n != 1]
    if len(numerator) > 1 or len(denominator) > 1 or len(irrational) > 1:
        return False
    if numerator and denominator and gcd(numerator[0], denominator[0]) != 1:
        return False
    if not irrational:
        return not denominator or denominator[0] > 1  # `-7/29` written as −(7/29)
    k = irrational[0]
    if k is sympy.pi:
        return True
    return (
        isinstance(k, sympy.Pow)
        and k.exp == sympy.Rational(1, 2)
        and isinstance(k.base, sympy.Integer)
        and int(k.base) > 1
        and all(e == 1 for e in sympy.factorint(int(k.base)).values())
    )


def _is_complex_standard(value: MathValue, _arg: str | None) -> bool:
    """`a + bi` with a and b each a simplest exact number — `5 + i`,
    `-1/2 + 5/2 i`, `3i`, `4` — not `(2 + 3i)(1 - i)` or `2 + 3i + i`
    (Class 11 complex numbers, D105)."""
    expr = _target(value)
    if expr is None:
        return False
    terms = list(expr.args) if isinstance(expr, sympy.Add) else [expr]
    real = [t for t in terms if sympy.I not in _flat_factors(_strip_negation(t))]
    imaginary = [t for t in terms if t not in real]
    if len(real) > 1 or len(imaginary) > 1:
        return False
    if real and not _is_simplest_exact(ExprValue(real[0]), None):
        return False
    if imaginary:
        factors = [f for f in _flat_factors(imaginary[0]) if f is not sympy.I]
        if len(factors) == len(_flat_factors(imaginary[0])) - 1:
            if factors and not _is_simplest_exact(
                ExprValue(sympy.Mul(*factors, evaluate=False)), None
            ):
                return False
        else:
            return False  # i appears more than once (i·i)
    return True


FORM_CHECKS: dict[str, Callable[[MathValue, str | None], bool]] = {
    "number": _is_number,
    "complex_standard": _is_complex_standard,
    "simplest_exact": _is_simplest_exact,
    "single_power": _is_single_power,
    "prime_factorization": _is_prime_factorization,
    "common_denominator": _is_common_denominator,
    "fraction_product": _is_fraction_product,
    "fraction": _is_fraction,
    "integer": _is_integer,
    "reduced_fraction": _is_reduced_fraction,
    "decimal": _is_decimal,
    "solved_for": _is_solved_for,
    "expanded": _is_expanded,
    "collected": _is_collected,
    "simplified": _is_simplified,
    "factored": _is_factored,
}


def parse_form(form: str) -> tuple[str, str | None]:
    name, _, arg = form.partition(":")
    if name not in FORM_CHECKS:
        raise ValueError(f"unknown form constraint '{form}'")
    return name, (arg or None)


def satisfies(value: MathValue, form: str) -> bool:
    name, arg = parse_form(form)
    return FORM_CHECKS[name](value, arg)


def failed_forms(value: MathValue, forms: list[str]) -> list[str]:
    return [form for form in forms if not satisfies(value, form)]
