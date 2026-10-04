"""MathJSON (MathLive / Cortex Compute Engine, *non-canonical* form) →
`MathValue`, through a closed whitelist of heads.

This is the Class 6–12 student input path (ARCHITECTURE.md D87, restoring
D12): the MathLive editor turns what the child builds visually into a
structured AST, and this module maps that AST onto unevaluated sympy
nodes. There's no string parsing of any kind here — a raw string in the
tree is only ever a symbol name or a quoted string literal — and an
unknown head, an `Error` node, or a value over `limits.py`'s caps fails
closed with `ValueError`. The verifier reports that as a malformed step.

The frontend must send the **non-canonical** form
(`ce.parse(latex, {canonical: false}).json`): canonicalisation reduces
`4/6` to `2/3` and reorders terms, destroying the literal form that form
constraints (`forms.py`) check.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import sympy

from studyhelp.mathexpr import builders, geometry
from studyhelp.mathexpr.limits import MAX_NODES, check_limits
from studyhelp.mathexpr.symbols import UNIT_VECTORS, angle_symbol_name, canonical_greek
from studyhelp.mathexpr.values import (
    ExprValue,
    FactValue,
    MathValue,
    RelationOp,
    RelationValue,
    SequenceBracket,
    SequenceValue,
    TextValue,
    symbol,
)

_SYMBOL_CONSTANTS: dict[str, Any] = {
    "Pi": sympy.pi,
    "ExponentialE": sympy.E,
    # Non-canonical MathLive output writes `e^x` with the bare symbol "e"
    # (verified against Compute Engine 0.147, D96) — same convention as
    # the text grammar: `e` is Euler's number.
    "e": sympy.E,
    # Likewise a typed `3i` arrives as `InvisibleOperator(3, "i")`: the
    # imaginary unit, as in the text grammar (Class 11 complex numbers, D105).
    "i": sympy.I,
    "ImaginaryUnit": sympy.I,
}
_RELATIONS: dict[str, RelationOp] = {
    "Equal": "=",
    "NotEqual": "!=",
    "Less": "<",
    "LessEqual": "<=",
    "Greater": ">",
    "GreaterEqual": ">=",
}
_UNARY_FUNCTIONS = {
    "Sin": "sin",
    "Cos": "cos",
    "Tan": "tan",
    "Cot": "cot",
    "Sec": "sec",
    "Csc": "csc",
    "Cosec": "cosec",
    "Arcsin": "arcsin",
    "Arccos": "arccos",
    "Arctan": "arctan",
    "Arccot": "arccot",
    "Arcsec": "arcsec",
    "Arccsc": "arccsc",
    "Ln": "ln",
    "Exp": "exp",
    "Abs": "abs",
    "Sqrt": "sqrt",
    "Factorial": "factorial",
}
_SEQUENCE_HEADS: dict[str, SequenceBracket] = {
    "Sequence": "none",
    "List": "bracket",
    "Tuple": "paren",
    "Set": "brace",
    "Pair": "paren",
    "Triple": "paren",
}

ARITHMETIC_HEADS = frozenset(
    {
        "Add",
        "Subtract",
        "Negate",
        "Multiply",
        "Divide",
        "Rational",
        "InvisibleOperator",
        "Delimiter",
        "Sequence",
        "List",
        "Tuple",
        "Set",
        "Pair",
        "Triple",
        *_RELATIONS,
    }
)
ALGEBRA_HEADS = ARITHMETIC_HEADS | {"Power", "Square", "Sqrt", "Root", "Abs", "Degrees", "Angle"}
GEOMETRY_HEADS = frozenset({*geometry.FACT_HEADS, "Triangle", "Conjugate"})
"""Structured-proof notation (D102): ∥ ⊥ ≅ ~, △ABC, and `\overline{AB}`
(which the Compute Engine reads as `Conjugate` — accepted only around a
segment; complex conjugates are a Class 11 concern)."""
SECONDARY_HEADS = (
    ALGEBRA_HEADS
    | {"Sin", "Cos", "Tan", "Cot", "Sec", "Csc", "Cosec"}
    | GEOMETRY_HEADS
    | {"Measurement"}  # ± — the quadratic formula, Class 10 (D108)
)
SENIOR_HEADS = SECONDARY_HEADS | {
    "Ln",
    "Log",
    "Lb",
    "Exp",
    "Factorial",
    "Binomial",
    "Arcsin",
    "Arccos",
    "Arctan",
    "Arccot",
    "Arcsec",
    "Arccsc",
    "Apply",
    "OverHat",
    "Matrix",
    # Calculus and ± typed with the editor's templates (D108).
    "Integrate",
    "D",
    "Limit",
    "Function",
    "Sum",
    "Tuple",
}
ALL_HEADS = SENIOR_HEADS


def _delimiter_bracket(node: list[Any]) -> SequenceBracket:
    """Compute Engine records the delimiters as a third argument:
    `"'(,)'"` for a parenthesised tuple, `"'[,]'"` for brackets, and
    `"','"` for a bare comma list with no brackets (verified, D96)."""
    style = node[2] if len(node) > 2 and isinstance(node[2], str) else "'(,)'"
    if style.startswith("'[") or style.startswith("["):
        return "bracket"
    if style in ("','", ","):
        return "none"
    return "paren"


class _Converter:
    def __init__(self, allowed_heads: frozenset[str]) -> None:
        self.allowed = allowed_heads
        self.visited = 0

    def tick(self) -> None:
        self.visited += 1
        if self.visited > MAX_NODES:
            raise ValueError("math input too large")

    # --- entry ------------------------------------------------------------
    def value(self, node: Any) -> MathValue:
        node = self._unwrap_object(node)
        plus_minus = _plus_minus_count(node)
        if plus_minus == 1:
            # `x = (5 ± √13)/2` is two lines: the + root and the − root (D108).
            self._require("Measurement")
            plus, minus = (self.value(_resolve_plus_minus(node, sign)) for sign in (1, -1))
            return SequenceValue(items=(plus, minus), bracket="none")
        if plus_minus > 1:
            raise ValueError("only one ± per line is supported")
        if isinstance(node, list) and node:
            head = node[0]
            if head in _RELATIONS:
                self._require(head)
                if len(node) != 3:
                    raise ValueError("chained relations are not supported")
                return RelationValue(
                    lhs=self.expr(node[1]), op=_RELATIONS[head], rhs=self.expr(node[2])
                )
            if head == "Matrix":
                self._require(head)
                return self._matrix(node[1:])
            if head in geometry.FACT_HEADS:
                self._require(head)
                if len(node) != 3:
                    raise ValueError("a fact compares exactly two figures")
                lhs, rhs = self.expr(node[1]), self.expr(node[2])
                return geometry.make_fact(geometry.FACT_HEADS[head], lhs, rhs)
            if head in _SEQUENCE_HEADS:
                self._require(head)
                items = self._sequence_items(node[1:])
                if head == "Sequence" and len(items) == 1:
                    return items[0]
                return SequenceValue(items=tuple(items), bracket=_SEQUENCE_HEADS[head])
            if head == "Delimiter":
                self._require(head)
                inner = node[1] if len(node) > 1 else ["Sequence"]
                inner = self._unwrap_object(inner)
                if isinstance(inner, list) and inner and inner[0] == "Sequence":
                    items = self._sequence_items(inner[1:])
                    if len(items) == 1:
                        return items[0]
                    return SequenceValue(items=tuple(items), bracket=_delimiter_bracket(node))
        if isinstance(node, str) and node.startswith("'") and node.endswith("'") and len(node) > 1:
            return TextValue(node[1:-1])
        return ExprValue(self.expr(node))

    def _sequence_items(self, raw_items: list[Any]) -> list[MathValue]:
        return [self.value(item) for item in raw_items]

    # --- expressions --------------------------------------------------------
    def expr(self, node: Any) -> Any:
        self.tick()
        node = self._unwrap_object(node)
        if isinstance(node, bool):
            raise ValueError("boolean is not a number")
        if isinstance(node, int | float):
            return builders.number(node)
        if isinstance(node, dict):
            if "num" in node:
                return builders.number(str(node["num"]).rstrip("."))
            raise ValueError("unsupported MathJSON object")
        if isinstance(node, str):
            return self._symbol(node)
        if not isinstance(node, list) or not node or not isinstance(node[0], str):
            raise ValueError("malformed MathJSON")
        head, args = node[0], node[1:]
        if head == "Error":
            raise ValueError("the editor reported a syntax error")
        self._require(head)
        handler = self._HANDLERS.get(head)
        if handler is not None:
            return handler(self, args)
        if head in _UNARY_FUNCTIONS:
            if len(args) != 1:
                raise ValueError(f"{head} takes one argument")
            return builders.function(_UNARY_FUNCTIONS[head], self.expr(args[0]))
        raise ValueError(f"unsupported MathJSON head '{head}'")

    def _require(self, head: str) -> None:
        if head not in self.allowed:
            raise ValueError(f"'{head}' is not allowed at this level")

    @staticmethod
    def _unwrap_object(node: Any) -> Any:
        if isinstance(node, dict):
            if "fn" in node:
                return node["fn"]
            if "sym" in node:
                return node["sym"]
            if "str" in node:
                return f"'{node['str']}'"
        return node

    def _symbol(self, name: str) -> Any:
        if name in _SYMBOL_CONSTANTS:
            return _SYMBOL_CONSTANTS[name]
        greek = canonical_greek(name)
        if greek is not None:
            # CE emits EulerGamma / GoldenRatio / Zeta / epsilonSymbol for
            # plain γ / φ / ζ / ε — always a variable in school maths (D97).
            return symbol(greek)
        if name in ("PositiveInfinity", "NegativeInfinity"):
            return sympy.oo if name == "PositiveInfinity" else -sympy.oo
        if name.startswith("'"):
            raise ValueError("text can't appear inside an expression")
        if not name.isidentifier() or len(name) > 12:
            raise ValueError(f"unsupported symbol '{name}'")
        return symbol(name)

    def _flatten(self, head: str, args: list[Any]) -> list[Any]:
        flat: list[Any] = []
        for arg in args:
            unwrapped = self._unwrap_object(arg)
            if isinstance(unwrapped, list) and unwrapped and unwrapped[0] == head:
                flat.extend(self._flatten(head, unwrapped[1:]))
            else:
                flat.append(arg)
        return flat

    def _sum_terms(self, node: Any) -> list[Any]:
        """Flatten one written sum into its terms. Compute Engine nests
        `a + b - c` as `Add(a, Subtract(b, c))` (verified, D96); an
        un-delimited nested Add/Subtract is the same written sum, while a
        `Delimiter` is a real bracket and stays one term."""
        unwrapped = self._unwrap_object(node)
        if isinstance(unwrapped, list) and unwrapped and unwrapped[0] in ("Add", "Subtract"):
            head, args = unwrapped[0], unwrapped[1:]
            self._require(head)
            self.tick()
            if not args:
                raise ValueError(f"empty {head}")
            if head == "Add":
                return [t for a in args for t in self._sum_terms(a)]
            if len(args) == 1:
                return [builders.neg(self.expr(args[0]))]
            return self._sum_terms(args[0]) + [builders.neg(self.expr(a)) for a in args[1:]]
        return [self.expr(node)]

    def _add(self, args: list[Any]) -> Any:
        terms = self._sum_terms(["Add", *args])
        return terms[0] if len(terms) == 1 else builders.add(*terms)

    def _subtract(self, args: list[Any]) -> Any:
        terms = self._sum_terms(["Subtract", *args])
        return terms[0] if len(terms) == 1 else builders.add(*terms)

    def _negate(self, args: list[Any]) -> Any:
        if len(args) != 1:
            raise ValueError("Negate takes one argument")
        return builders.neg(self.expr(args[0]))

    def _multiply(self, args: list[Any]) -> Any:
        factors = [self.expr(a) for a in self._flatten("Multiply", args)]
        if not factors:
            raise ValueError("empty product")
        return factors[0] if len(factors) == 1 else builders.mul(*factors)

    def _invisible(self, args: list[Any]) -> Any:
        unwrapped = [self._unwrap_object(a) for a in args]
        # `3\frac{1}{2}` — a whole number juxtaposed with a simple fraction
        # is a mixed number in school notation, not 3 × 1/2.
        if (
            len(unwrapped) == 2
            and isinstance(unwrapped[0], int)
            and not isinstance(unwrapped[0], bool)
            and isinstance(unwrapped[1], list)
            and len(unwrapped[1]) == 3
            and unwrapped[1][0] in ("Divide", "Rational")
            and all(isinstance(x, int) and not isinstance(x, bool) for x in unwrapped[1][1:])
        ):
            self.tick()
            return builders.mixed(unwrapped[0], unwrapped[1][1], unwrapped[1][2])
        return self._multiply(args)

    def _divide(self, args: list[Any]) -> Any:
        if len(args) != 2:
            raise ValueError("Divide takes two arguments")
        return builders.div(self.expr(args[0]), self.expr(args[1]))

    def _power(self, args: list[Any]) -> Any:
        if len(args) != 2:
            raise ValueError("Power takes two arguments")
        return builders.power(self.expr(args[0]), self.expr(args[1]))

    def _square(self, args: list[Any]) -> Any:
        if len(args) != 1:
            raise ValueError("Square takes one argument")
        return builders.power(self.expr(args[0]), sympy.Integer(2))

    def _root(self, args: list[Any]) -> Any:
        if len(args) != 2:
            raise ValueError("Root takes two arguments")
        return builders.root(self.expr(args[0]), self.expr(args[1]))

    def _lb(self, args: list[Any]) -> Any:
        if len(args) != 1:
            raise ValueError("Lb takes one argument")
        return builders.function("log", self.expr(args[0]), sympy.Integer(2))

    def _degrees(self, args: list[Any]) -> Any:
        if len(args) != 1:
            raise ValueError("Degrees takes one argument")
        return builders.degrees(self.expr(args[0]))

    def _angle(self, args: list[Any]) -> Any:
        """`∠ABC` → `Angle("A", "B", "C")` → the symbol `angle_ABC`."""
        points = [self._unwrap_object(a) for a in args]
        if not points or not all(isinstance(p, str) and len(p) == 1 for p in points):
            raise ValueError("an angle is named by 1 to 3 capital letters")
        return symbol(angle_symbol_name("".join(points)))

    def _matrix(self, args: list[Any]) -> MathValue:
        """`Matrix(List(List(1, 2), List(3, 4)), "'[]'"?)` → a bracket list
        of bracket rows (D106)."""
        rows = self._unwrap_object(args[0]) if args else None
        if not (isinstance(rows, list) and rows and rows[0] == "List"):
            raise ValueError("malformed matrix")
        out: list[MathValue] = []
        for row in rows[1:]:
            row = self._unwrap_object(row)
            if not (isinstance(row, list) and row and row[0] == "List"):
                raise ValueError("malformed matrix row")
            out.append(
                SequenceValue(
                    items=tuple(ExprValue(self.expr(e)) for e in row[1:]), bracket="bracket"
                )
            )
        if len({len(r.items) for r in out if isinstance(r, SequenceValue)}) != 1:
            raise ValueError("matrix rows must have the same length")
        return SequenceValue(items=tuple(out), bracket="bracket")

    def _overhat(self, args: list[Any]) -> Any:
        """`\\hat{i}` → the unit-vector symbol `ihat` (D106)."""
        letter = self._unwrap_object(args[0]) if len(args) == 1 else None
        name = (
            {v: k for k, v in UNIT_VECTORS.items()}.get(letter) if isinstance(letter, str) else None
        )
        if name is None:
            raise ValueError("only î, ĵ and k̂ are supported")
        return symbol(name)

    def _variable(self, node: Any) -> Any:
        name = self._unwrap_object(node)
        if not (isinstance(name, str) and name.isidentifier() and len(name) <= 3):
            raise ValueError("expected a variable like x")
        return symbol(name)

    def _bounds(self, node: Any) -> tuple[Any, Any, Any]:
        """`Tuple(x, a, b)` → (x, a, b) for ∫ₐᵇ and Σ."""
        node = self._unwrap_object(node)
        if not (isinstance(node, list) and len(node) == 4 and node[0] == "Tuple"):
            raise ValueError("expected limits like (x, a, b)")
        return self._variable(node[1]), self.expr(node[2]), self.expr(node[3])

    def _integrate(self, args: list[Any]) -> Any:
        if len(args) != 2:
            raise ValueError("an integral needs an integrand and dx")
        body = self.expr(args[0])
        limits = self._unwrap_object(args[1])
        if isinstance(limits, list):
            return sympy.Integral(body, self._bounds(limits))
        return sympy.Integral(body, self._variable(limits))

    def _derivative(self, args: list[Any]) -> Any:
        if len(args) != 2:
            raise ValueError("d/dx needs an expression and a variable")
        return sympy.Derivative(self.expr(args[0]), self._variable(args[1]))

    def _limit(self, args: list[Any]) -> Any:
        """`Limit(Function(body, x), a)` → lim_{x→a} body (two-sided)."""
        if len(args) != 2:
            raise ValueError("a limit needs an expression and a point")
        fn = self._unwrap_object(args[0])
        if not (isinstance(fn, list) and len(fn) == 3 and fn[0] == "Function"):
            raise ValueError("a limit needs x → a")
        var = self._variable(fn[2])
        return sympy.Limit(self.expr(fn[1]), var, self.expr(args[1]), dir="+-")

    def _sum(self, args: list[Any]) -> Any:
        if len(args) != 2:
            raise ValueError("Σ needs a term and limits")
        return sympy.Sum(self.expr(args[0]), self._bounds(args[1]))

    def _triangle(self, args: list[Any]) -> Any:
        points = [self._unwrap_object(a) for a in args]
        if not all(isinstance(p, str) and len(p) == 1 for p in points):
            raise ValueError("a triangle is named by 3 capital letters")
        return geometry.triangle("".join(points))

    def _overline(self, args: list[Any]) -> Any:
        """`\overline{AB}` (segment notation) arrives as `Conjugate`."""
        if len(args) != 1:
            raise ValueError("unsupported overline")
        inner = self.expr(args[0])
        if geometry.segment_points(inner) is None:
            raise ValueError("an overline names a segment, like AB")
        return inner

    def _binomial(self, args: list[Any]) -> Any:
        if len(args) != 2:
            raise ValueError("Binomial takes two arguments")
        return builders.function("binomial", self.expr(args[0]), self.expr(args[1]))

    def _apply(self, args: list[Any]) -> Any:
        """`sin^{-1} x` arrives as `Apply(InverseFunction(Sin), x)`."""
        if len(args) != 2:
            raise ValueError("unsupported function application")
        fn = self._unwrap_object(args[0])
        if (
            isinstance(fn, list)
            and len(fn) == 2
            and fn[0] == "InverseFunction"
            and isinstance(fn[1], str)
            and fn[1] in _UNARY_FUNCTIONS
            and _UNARY_FUNCTIONS[fn[1]] in builders.INVERSE_TRIG
        ):
            inverse = builders.INVERSE_TRIG[_UNARY_FUNCTIONS[fn[1]]]
            return builders.function(inverse, self.expr(args[1]))
        raise ValueError("unsupported function application")

    def _log(self, args: list[Any]) -> Any:
        if len(args) == 1:
            # School convention: log without a base is base 10.
            return builders.function("log", self.expr(args[0]), sympy.Integer(10))
        if len(args) == 2:
            return builders.function("log", self.expr(args[0]), self.expr(args[1]))
        raise ValueError("Log takes one or two arguments")

    def _delimiter(self, args: list[Any]) -> Any:
        if not args:
            raise ValueError("empty brackets")
        inner = self._unwrap_object(args[0])
        if isinstance(inner, list) and inner and inner[0] == "Sequence":
            if len(inner) != 2:
                raise ValueError("a list can't appear inside an expression")
            return self.expr(inner[1])
        return self.expr(inner)

    _HANDLERS: dict[str, Callable[[_Converter, list[Any]], Any]] = {
        "Add": _add,
        "Subtract": _subtract,
        "Negate": _negate,
        "Multiply": _multiply,
        "InvisibleOperator": _invisible,
        "Divide": _divide,
        "Rational": _divide,
        "Power": _power,
        "Square": _square,
        "Root": _root,
        "Log": _log,
        "Lb": _lb,
        "Degrees": _degrees,
        "Angle": _angle,
        "Triangle": _triangle,
        "OverHat": _overhat,
        "Conjugate": _overline,
        "Binomial": _binomial,
        "Apply": _apply,
        "Delimiter": _delimiter,
        "Integrate": _integrate,
        "D": _derivative,
        "Limit": _limit,
        "Sum": _sum,
    }


def _plus_minus_count(node: Any) -> int:
    if isinstance(node, list):
        here = 1 if node and node[0] == "Measurement" else 0
        return here + sum(_plus_minus_count(child) for child in node[1:])
    return 0


def _resolve_plus_minus(node: Any, sign: int) -> Any:
    """Replace the one `Measurement(a, b)` (a ± b) by a + b or a − b."""
    if isinstance(node, list):
        if node and node[0] == "Measurement" and len(node) == 3:
            return ["Add", node[1], node[2]] if sign > 0 else ["Subtract", node[1], node[2]]
        return [node[0], *(_resolve_plus_minus(child, sign) for child in node[1:])]
    return node


def _check(value: MathValue) -> MathValue:
    if isinstance(value, ExprValue):
        check_limits(value.expr)
    elif isinstance(value, RelationValue | FactValue):
        check_limits(value.lhs)
        check_limits(value.rhs)
    elif isinstance(value, SequenceValue):
        for item in value.items:
            _check(item)
    return value


def from_mathjson(node: Any, *, allowed_heads: frozenset[str] = ALL_HEADS) -> MathValue:
    """Convert a non-canonical MathJSON tree. Raises `ValueError` on
    anything outside the whitelist, on editor `Error` nodes, and over the
    size limits."""
    try:
        return _check(_Converter(allowed_heads).value(node))
    except RecursionError as exc:
        raise ValueError("math input nested too deeply") from exc
