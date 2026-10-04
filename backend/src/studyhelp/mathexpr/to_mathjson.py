"""`MathValue` → non-canonical MathJSON, the exact inverse of
`mathjson.from_mathjson` on everything the restricted grammar can build.

Used to generate engine golden cases and malrule-injected wrong lines
(what a student would have submitted from the MathLive editor), and by
tests. Never on the request path."""

from __future__ import annotations

from typing import Any

import sympy

from studyhelp.mathexpr import geometry
from studyhelp.mathexpr.builders import is_degrees
from studyhelp.mathexpr.symbols import UNIT_VECTORS, angle_points
from studyhelp.mathexpr.values import (
    ExprValue,
    FactValue,
    MathValue,
    RelationValue,
    SequenceValue,
    TextValue,
)

_RELATION_HEADS = {
    "=": "Equal",
    "!=": "NotEqual",
    "<": "Less",
    "<=": "LessEqual",
    ">": "Greater",
    ">=": "GreaterEqual",
}
_FUNCTIONS = (
    (sympy.asin, "Arcsin"),
    (sympy.acos, "Arccos"),
    (sympy.atan, "Arctan"),
    (sympy.acot, "Arccot"),
    (sympy.asec, "Arcsec"),
    (sympy.acsc, "Arccsc"),
    (sympy.binomial, "Binomial"),
    (sympy.sin, "Sin"),
    (sympy.cos, "Cos"),
    (sympy.tan, "Tan"),
    (sympy.cot, "Cot"),
    (sympy.sec, "Sec"),
    (sympy.csc, "Csc"),
    (sympy.log, "Ln"),
    (sympy.exp, "Exp"),
    (sympy.Abs, "Abs"),
    (sympy.factorial, "Factorial"),
)


def _number(expr: Any) -> Any:
    if isinstance(expr, sympy.Integer):
        value = int(expr)
        return value if value >= 0 else ["Negate", -value]
    if isinstance(expr, sympy.Float):
        text = str(expr)
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        if text.startswith("-"):
            return ["Negate", {"num": text[1:]}]
        return {"num": text}
    if isinstance(expr, sympy.Rational):
        node = ["Divide", abs(int(expr.p)), int(expr.q)]
        return node if expr > 0 else ["Negate", node]
    raise ValueError(f"unsupported number {expr!r}")


def _expr(expr: Any) -> Any:
    if expr is sympy.oo:
        return "PositiveInfinity"
    if expr is -sympy.oo:
        return "NegativeInfinity"
    if isinstance(expr, sympy.Number):
        return _number(expr)
    if isinstance(expr, sympy.Symbol):
        if expr.name in UNIT_VECTORS:
            return ["OverHat", UNIT_VECTORS[expr.name]]
        points = angle_points(expr.name)
        return ["Angle", *points] if points is not None else expr.name
    if expr is sympy.pi:
        return "Pi"
    if expr is sympy.E:
        return "ExponentialE"
    if expr is sympy.I:
        return "ImaginaryUnit"
    points = geometry.triangle_points(expr)
    if points is not None:
        return ["Triangle", *points]
    if isinstance(expr, sympy.Integral):
        (limits,) = expr.limits
        if len(limits) == 3:
            bounds = ["Tuple", limits[0].name, _expr(limits[1]), _expr(limits[2])]
            return ["Integrate", _expr(expr.function), bounds]
        return ["Integrate", _expr(expr.function), limits[0].name]
    if isinstance(expr, sympy.Derivative):
        return ["D", _expr(expr.expr), expr.variables[0].name]
    if isinstance(expr, sympy.Limit):
        body, var, point = expr.args[0], expr.args[1], expr.args[2]
        return ["Limit", ["Function", _expr(body), var.name], _expr(point)]
    if isinstance(expr, sympy.Sum):
        var, lo, hi = expr.limits[0]
        return ["Sum", _expr(expr.function), ["Tuple", var.name, _expr(lo), _expr(hi)]]
    if isinstance(expr, sympy.Add):
        return ["Add", *(_expr(a) for a in expr.args)]
    if isinstance(expr, sympy.Mul):
        degrees = is_degrees(expr)
        if degrees is not None:
            return ["Degrees", _expr(degrees)]
        args = list(expr.args)
        if args[0] == -1 and len(args) >= 2:
            rest = args[1] if len(args) == 2 else sympy.Mul(*args[1:], evaluate=False)
            return ["Negate", _expr(rest)]
        numerator = [a for a in args if not (isinstance(a, sympy.Pow) and a.exp == -1)]
        denominator = [a.base for a in args if isinstance(a, sympy.Pow) and a.exp == -1]
        num = _product(numerator) if numerator else 1
        if not denominator:
            return num
        return ["Divide", num, _product(denominator)]
    if isinstance(expr, sympy.Pow):
        base, exponent = expr.args
        if exponent == sympy.Rational(1, 2):
            return ["Sqrt", _expr(base)]
        if exponent == -1:
            return ["Divide", 1, _expr(base)]
        if isinstance(exponent, sympy.Pow) and exponent.exp == -1:
            return ["Root", _expr(base), _expr(exponent.base)]
        return ["Power", _expr(base), _expr(exponent)]
    for func, head in _FUNCTIONS:
        if isinstance(expr, func):
            return [head, *(_expr(a) for a in expr.args)]
    raise ValueError(f"no MathJSON form for {expr!r}")


def _product(factors: list[Any]) -> Any:
    if len(factors) == 1:
        return _expr(factors[0])
    return ["Multiply", *(_expr(f) for f in factors)]


def to_mathjson(value: MathValue) -> Any:
    if isinstance(value, ExprValue):
        return _expr(value.expr)
    if isinstance(value, RelationValue):
        return [_RELATION_HEADS[value.op], _expr(value.lhs), _expr(value.rhs)]
    if isinstance(value, SequenceValue):
        from studyhelp.mathexpr.render import matrix_rows

        rows = matrix_rows(value)
        if rows is not None:
            return ["Matrix", ["List", *(["List", *(_expr(e) for e in row)] for row in rows)]]
        items = [to_mathjson(item) for item in value.items]
        if value.bracket == "brace":
            return ["Set", *items]
        if value.bracket == "paren":
            return ["Delimiter", ["Sequence", *items]]
        if value.bracket == "bracket":
            return ["List", *items]
        return ["Sequence", *items]
    if isinstance(value, TextValue):
        return f"'{value.text}'"
    if isinstance(value, FactValue):
        return [geometry.HEAD_OF_FACT[value.kind], _expr(value.lhs), _expr(value.rhs)]
    raise TypeError(f"not a MathValue: {value!r}")
