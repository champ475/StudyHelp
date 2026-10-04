"""Unevaluated sympy constructors shared by both parsers (`text_parser.py`
for authored/LLM text, `mathjson.py` for student MathJSON), so the same
written form produces the same tree whichever way it arrived.

Literal-form conventions (what `forms.py` relies on):

- integer literal → `sympy.Integer` (a negated literal is `Integer(-n)`)
- decimal literal → `sympy.Float` at `DECIMAL_DPS` precision; exactified
  back to a `Rational` from its own digits before any symbolic solve
- `a / b` → `Mul(a, Pow(b, -1))`, unevaluated, never an auto-reduced
  `Rational` — `4/6` must stay distinguishable from `2/3`
- `a - b` → `Add(a, neg(b))`
- mixed number `3 1/2` → `Add(3, 1/2)` with the fraction kept literal
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from typing import Any

import sympy

DECIMAL_DPS = 40


def number(raw: str | int | float) -> Any:
    if isinstance(raw, bool):
        raise ValueError("boolean is not a number")
    if isinstance(raw, int):
        return sympy.Integer(raw)
    text = repr(raw) if isinstance(raw, float) else raw.strip()
    try:
        parsed = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"'{raw}' is not a number") from exc
    if not parsed.is_finite():
        raise ValueError(f"'{raw}' is not a finite number")
    if "." not in text and "e" not in text.lower():
        return sympy.Integer(int(parsed))
    return sympy.Float(text, DECIMAL_DPS)


def neg(a: Any) -> Any:
    # Fold "-" into a positive literal (`-3` is the number -3), but keep
    # the negation of an already-negative literal visible: `5 - (-3)` must
    # stay "minus negative three" for integer work and its malrules (D99).
    if isinstance(a, sympy.Integer | sympy.Float) and a >= 0:
        return -a
    return sympy.Mul(sympy.Integer(-1), a, evaluate=False)


def add(*terms: Any) -> Any:
    """Never flattens: the parsers collect a whole `a + b - c` chain into
    one call, so a nested `Add` here is always a parenthesised group the
    student actually wrote (`2(x + 1)` stays a product of a sum)."""
    return sympy.Add(*terms, evaluate=False)


def sub(a: Any, b: Any) -> Any:
    return add(a, neg(b))


def mul(*factors: Any) -> Any:
    return sympy.Mul(*factors, evaluate=False)


def div(a: Any, b: Any) -> Any:
    if b == 0:
        raise ValueError("division by zero")
    return sympy.Mul(a, sympy.Pow(b, sympy.Integer(-1), evaluate=False), evaluate=False)


def power(base: Any, exponent: Any) -> Any:
    return sympy.Pow(base, exponent, evaluate=False)


def sqrt(arg: Any) -> Any:
    return sympy.Pow(arg, sympy.Rational(1, 2), evaluate=False)


def root(arg: Any, degree: Any) -> Any:
    if isinstance(degree, sympy.Integer) and degree != 0:
        return sympy.Pow(arg, sympy.Rational(1, int(degree)), evaluate=False)
    return sympy.Pow(arg, sympy.Pow(degree, sympy.Integer(-1), evaluate=False), evaluate=False)


def mixed(whole: int, numerator: int, denominator: int) -> Any:
    if denominator == 0:
        raise ValueError("division by zero")
    return sympy.Add(
        sympy.Integer(whole),
        div(sympy.Integer(numerator), sympy.Integer(denominator)),
        evaluate=False,
    )


_FUNCTIONS: dict[str, Callable[..., Any]] = {
    "sin": lambda x: sympy.sin(x, evaluate=False),
    "cos": lambda x: sympy.cos(x, evaluate=False),
    "tan": lambda x: sympy.tan(x, evaluate=False),
    "cot": lambda x: sympy.cot(x, evaluate=False),
    "sec": lambda x: sympy.sec(x, evaluate=False),
    "csc": lambda x: sympy.csc(x, evaluate=False),
    # NCERT writes cosec, not csc.
    "cosec": lambda x: sympy.csc(x, evaluate=False),
    "arcsin": lambda x: sympy.asin(x, evaluate=False),
    "arccos": lambda x: sympy.acos(x, evaluate=False),
    "arctan": lambda x: sympy.atan(x, evaluate=False),
    "arccot": lambda x: sympy.acot(x, evaluate=False),
    "arcsec": lambda x: sympy.asec(x, evaluate=False),
    "arccosec": lambda x: sympy.acsc(x, evaluate=False),
    "arccsc": lambda x: sympy.acsc(x, evaluate=False),
    "binomial": lambda n, k: sympy.binomial(n, k, evaluate=False),
    "ln": lambda x: sympy.log(x, evaluate=False),
    "log": lambda x, base=None: (
        sympy.log(x, evaluate=False)
        if base is None
        else div(sympy.log(x, evaluate=False), sympy.log(base, evaluate=False))
    ),
    "exp": lambda x: sympy.exp(x, evaluate=False),
    "abs": lambda x: sympy.Abs(x, evaluate=False),
    "sqrt": sqrt,
    "factorial": lambda x: sympy.factorial(x, evaluate=False),
    # Calculus in authoring text and renders (D108): integrate(f, x),
    # integrate(f, x, a, b), diff(f, x), limit(f, x, a), sum(f, k, a, b).
    "integrate": lambda f, x, a=None, b=None: _integral(f, x, a, b),
    "diff": lambda f, x: sympy.Derivative(f, _bound_variable(x)),
    "limit": lambda f, x, a: sympy.Limit(f, _bound_variable(x), a, dir="+-"),
    "sum": lambda f, k, a, b: sympy.Sum(f, (_bound_variable(k), a, b)),
}


def _bound_variable(x: Any) -> Any:
    if not isinstance(x, sympy.Symbol):
        raise ValueError("the variable of integration/differentiation must be a letter")
    return x


def _integral(f: Any, x: Any, a: Any, b: Any) -> Any:
    x = _bound_variable(x)
    if a is None and b is None:
        return sympy.Integral(f, x)
    if a is None or b is None:
        raise ValueError("a definite integral needs both limits")
    return sympy.Integral(f, (x, a, b))


FUNCTION_NAMES = frozenset(_FUNCTIONS)

INVERSE_TRIG = {
    "sin": "arcsin",
    "cos": "arccos",
    "tan": "arctan",
    "cot": "arccot",
    "sec": "arcsec",
    "csc": "arccsc",
    "cosec": "arccosec",
}
"""`sin^-1` → `arcsin`: NCERT's notation for inverse trig (Class 12 Ch 2)."""


def degrees(value: Any) -> Any:
    """`30°` → `30·(π/180)`, kept unevaluated so it still renders as 30°
    while evaluating exactly (sin 30° = 1/2)."""
    return sympy.Mul(value, div(sympy.pi, sympy.Integer(180)), evaluate=False)


def is_degrees(expr: Any) -> Any | None:
    """The degree count if `expr` is literally `degrees(k)`, else `None`."""
    if isinstance(expr, sympy.Mul) and len(expr.args) == 2:
        value, unit = expr.args
        if (
            isinstance(unit, sympy.Mul)
            and len(unit.args) == 2
            and unit.args[0] is sympy.pi
            and isinstance(unit.args[1], sympy.Pow)
            and unit.args[1].base == 180
            and unit.args[1].exp == -1
        ):
            return value
    return None


def function(name: str, *args: Any) -> Any:
    try:
        builder = _FUNCTIONS[name]
    except KeyError:
        raise ValueError(f"unsupported function '{name}'") from None
    try:
        return builder(*args)
    except TypeError as exc:
        raise ValueError(f"wrong number of arguments to '{name}'") from exc


CONSTANTS: dict[str, Any] = {
    "pi": sympy.pi,
    "π": sympy.pi,
    "e": sympy.E,
    "i": sympy.I,
    "infinity": sympy.oo,
}
