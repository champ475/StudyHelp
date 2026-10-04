"""Render a `MathValue` back to text (for logs, LLM prompts, classifier
input) or LaTeX (for the worked example the frontend renders with KaTeX).

Both styles walk the *unevaluated* tree and preserve the literal form the
student wrote (`4/6`, `3x - x`, `2(x + 1)`), so a reader sees what was
actually submitted, not sympy's canonical simplification. The text style
round-trips through `text_parser.parse_text`.
"""

from __future__ import annotations

from typing import Any

import sympy

from studyhelp.mathexpr import geometry
from studyhelp.mathexpr.builders import is_degrees
from studyhelp.mathexpr.symbols import (
    GREEK_NAMES,
    LATEX_COMMAND,
    UNIT_VECTOR_GLYPHS,
    UNIT_VECTORS,
    angle_points,
)
from studyhelp.mathexpr.values import (
    ExprValue,
    FactValue,
    MathValue,
    RelationValue,
    SequenceValue,
    TextValue,
)

_PREC_ADD = 1
_PREC_MUL = 2
_PREC_UNARY = 3
_PREC_POW = 4
_PREC_ATOM = 5

_FUNCTION_NAMES = (
    (sympy.asin, "arcsin"),
    (sympy.acos, "arccos"),
    (sympy.atan, "arctan"),
    (sympy.acot, "arccot"),
    (sympy.asec, "arcsec"),
    (sympy.acsc, "arccosec"),
    (sympy.sin, "sin"),
    (sympy.cos, "cos"),
    (sympy.tan, "tan"),
    (sympy.cot, "cot"),
    (sympy.sec, "sec"),
    (sympy.csc, "cosec"),
    (sympy.log, "ln"),
    (sympy.exp, "exp"),
)
"""Text names round-trip through the grammar; `csc` prints as NCERT's
`cosec`."""

_LATEX_FUNCTION = {
    "arcsin": r"\sin^{-1}",
    "arccos": r"\cos^{-1}",
    "arctan": r"\tan^{-1}",
    "arccot": r"\cot^{-1}",
    "arcsec": r"\sec^{-1}",
    "arccosec": r"\operatorname{cosec}^{-1}",
    "cosec": r"\operatorname{cosec}",
}
"""NCERT writes inverse trig as sin⁻¹ (Class 12 Ch 2) and cosec, not csc."""


def _is_negative_term(expr: Any) -> bool:
    if isinstance(expr, sympy.Number):
        return bool(expr < 0)
    return isinstance(expr, sympy.Mul) and bool(expr.args) and _is_negative_term(expr.args[0])


def _negate_term(expr: Any) -> Any:
    if isinstance(expr, sympy.Number):
        return -expr
    first, *rest = expr.args
    if first == -1:
        return rest[0] if len(rest) == 1 else sympy.Mul(*rest, evaluate=False)
    return sympy.Mul(-first, *rest, evaluate=False)


def _number_text(expr: Any) -> str:
    if isinstance(expr, sympy.Float):
        text = str(expr)
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return text or "0"
    return str(expr)


class _Printer:
    def __init__(self, latex: bool) -> None:
        self.latex = latex

    def wrap(self, text: str, inner: int, outer: int) -> str:
        if inner >= outer:
            return text
        return rf"\left({text}\right)" if self.latex else f"({text})"

    def group(self, text: str) -> str:
        return "{" + text + "}" if self.latex else text

    def expr(self, expr: Any) -> tuple[str, int]:
        if expr is sympy.oo:
            return (r"\infty" if self.latex else "infinity"), _PREC_ATOM
        if expr is -sympy.oo:
            return (r"-\infty" if self.latex else "-infinity"), _PREC_UNARY
        if isinstance(expr, sympy.Rational) and not isinstance(expr, sympy.Integer):
            sign = "-" if expr < 0 else ""
            p, q = abs(int(expr.p)), int(expr.q)
            body = rf"\frac{{{p}}}{{{q}}}" if self.latex else f"{p}/{q}"
            return sign + body, (_PREC_UNARY if sign else _PREC_MUL)
        if isinstance(expr, sympy.Number):
            text = _number_text(expr)
            return text, (_PREC_UNARY if _is_negative_term(expr) else _PREC_ATOM)
        if isinstance(expr, sympy.Symbol):
            name = expr.name
            if self.latex and name in GREEK_NAMES:
                return LATEX_COMMAND[name], _PREC_ATOM
            if name in UNIT_VECTORS:
                if self.latex:
                    return rf"\hat{{{UNIT_VECTORS[name]}}}", _PREC_ATOM
                return UNIT_VECTOR_GLYPHS[name], _PREC_ATOM
            points = angle_points(name)
            if points is not None:
                return (rf"\angle {points}" if self.latex else f"∠{points}"), _PREC_ATOM
            return name, _PREC_ATOM
        if expr is sympy.pi:
            return (r"\pi" if self.latex else "pi"), _PREC_ATOM
        if expr is sympy.E:
            return "e", _PREC_ATOM
        if expr is sympy.I:
            return "i", _PREC_ATOM
        points = geometry.triangle_points(expr)
        if points is not None:
            return (rf"\triangle {points}" if self.latex else f"△{points}"), _PREC_ATOM
        calculus = self.calculus(expr)
        if calculus is not None:
            return calculus, _PREC_MUL
        if isinstance(expr, sympy.Add):
            return self.add(expr)
        if isinstance(expr, sympy.Mul):
            return self.mul(expr)
        if isinstance(expr, sympy.Pow):
            return self.pow(expr)
        if isinstance(expr, sympy.factorial):
            body, prec = self.expr(expr.args[0])
            return self.wrap(body, prec, _PREC_ATOM) + "!", _PREC_POW
        if isinstance(expr, sympy.binomial):
            n, k = (self.expr(a)[0] for a in expr.args)
            return (rf"\binom{{{n}}}{{{k}}}" if self.latex else f"binomial({n}, {k})"), _PREC_ATOM
        if isinstance(expr, sympy.Abs):
            body = self.expr(expr.args[0])[0]
            return (rf"\left|{body}\right|" if self.latex else f"abs({body})"), _PREC_ATOM
        for func, name in _FUNCTION_NAMES:
            if isinstance(expr, func):
                args = ", ".join(self.expr(a)[0] for a in expr.args)
                if self.latex:
                    command = _LATEX_FUNCTION.get(name, "\\" + name)
                    return rf"{command}\left({args}\right)", _PREC_ATOM
                return f"{name}({args})", _PREC_ATOM
        return str(expr), _PREC_ATOM

    def calculus(self, expr: Any) -> str | None:
        """∫, d/dx, lim, Σ for logs, prompts and KaTeX (D108). The text form
        is for reading; student lines are re-read from MathJSON, never
        from this text."""
        if isinstance(expr, sympy.Integral):
            body = self.expr(expr.function)[0]
            (limits,) = expr.limits
            var = limits[0].name
            if len(limits) == 3:
                lo, hi = (self.expr(b)[0] for b in limits[1:])
                if self.latex:
                    return rf"\int_{{{lo}}}^{{{hi}}} {body}\,\mathrm{{d}}{var}"
                return f"integrate({body}, {var}, {lo}, {hi})"
            return rf"\int {body}\,\mathrm{{d}}{var}" if self.latex else f"integrate({body}, {var})"
        if isinstance(expr, sympy.Derivative):
            body = self.expr(expr.expr)[0]
            var = expr.variables[0].name
            if self.latex:
                return rf"\frac{{\mathrm{{d}}}}{{\mathrm{{d}}{var}}}\left({body}\right)"
            return f"diff({body}, {var})"
        if isinstance(expr, sympy.Limit):
            body, var, point = expr.args[0], expr.args[1], expr.args[2]
            body_text, point_text = self.expr(body)[0], self.expr(point)[0]
            if self.latex:
                return rf"\lim_{{{var.name}\to {point_text}}} {body_text}"
            return f"limit({body_text}, {var.name}, {point_text})"
        if isinstance(expr, sympy.Sum):
            body = self.expr(expr.function)[0]
            var, lo, hi = expr.limits[0]
            lo_text, hi_text = self.expr(lo)[0], self.expr(hi)[0]
            if self.latex:
                return rf"\sum_{{{var.name}={lo_text}}}^{{{hi_text}}} {body}"
            return f"sum({body}, {var.name}, {lo_text}, {hi_text})"
        return None

    def add(self, expr: Any) -> tuple[str, int]:
        parts: list[str] = []
        for index, term in enumerate(expr.args):
            if index > 0 and _is_negative_term(term):
                body, prec = self.expr(_negate_term(term))
                # `5 - (-3)`: a subtracted negative keeps its brackets.
                outer = _PREC_ATOM if body.startswith("-") else _PREC_MUL
                parts.append(" - " + self.wrap(body, prec, outer))
            else:
                body, prec = self.expr(term)
                if index > 0:
                    parts.append(" + " + self.wrap(body, prec, _PREC_ADD + 1))
                else:
                    parts.append(self.wrap(body, prec, _PREC_ADD))
        return "".join(parts), _PREC_ADD

    def mul(self, expr: Any) -> tuple[str, int]:
        degrees = is_degrees(expr)
        if degrees is not None:
            body, prec = self.expr(degrees)
            mark = r"^{\circ}" if self.latex else "°"
            return self.wrap(body, prec, _PREC_ATOM) + mark, _PREC_POW
        args = list(expr.args)
        if args and args[0] == -1 and len(args) >= 2:
            rest = args[1] if len(args) == 2 else sympy.Mul(*args[1:], evaluate=False)
            body, prec = self.expr(rest)
            return "-" + self.wrap(body, prec, _PREC_POW), _PREC_UNARY
        numerator = [a for a in args if not (isinstance(a, sympy.Pow) and a.exp == -1)]
        denominator = [a.base for a in args if isinstance(a, sympy.Pow) and a.exp == -1]
        num_text, num_prec = self.product(numerator) if numerator else ("1", _PREC_ATOM)
        if not denominator:
            return num_text, num_prec
        den_text, den_prec = self.product(denominator)
        if self.latex:
            return rf"\frac{{{num_text}}}{{{den_text}}}", _PREC_MUL
        return (
            self.wrap(num_text, num_prec, _PREC_MUL)
            + "/"
            + self.wrap(den_text, den_prec, _PREC_POW),
            _PREC_MUL,
        )

    def product(self, factors: list[Any]) -> tuple[str, int]:
        if len(factors) == 1:
            return self.expr(factors[0])
        out = ""
        for index, factor in enumerate(factors):
            body, prec = self.expr(factor)
            piece = self.wrap(body, prec, _PREC_MUL + 1)
            if index == 0:
                out = piece
                continue
            previous = factors[index - 1]
            implicit = (
                isinstance(previous, sympy.Number)
                and not isinstance(factor, sympy.Number)
                and not piece.startswith("-")
            ) or (geometry.is_point(previous) and geometry.is_point(factor))  # segment AB
            if implicit:
                out += piece
            else:
                out += (r" \cdot " if self.latex else "*") + piece
        return out, _PREC_MUL

    def pow(self, expr: Any) -> tuple[str, int]:
        base, exponent = expr.args
        if exponent == sympy.Rational(1, 2):
            inner = self.expr(base)[0]
            return (rf"\sqrt{{{inner}}}" if self.latex else f"sqrt({inner})"), _PREC_ATOM
        if exponent == -1:
            body, prec = self.expr(base)
            if self.latex:
                return rf"\frac{{1}}{{{body}}}", _PREC_MUL
            return "1/" + self.wrap(body, prec, _PREC_POW), _PREC_MUL
        base_text, base_prec = self.expr(base)
        exp_text, exp_prec = self.expr(exponent)
        if self.latex:
            return self.wrap(base_text, base_prec, _PREC_ATOM) + "^{" + exp_text + "}", _PREC_POW
        return (
            self.wrap(base_text, base_prec, _PREC_ATOM)
            + "^"
            + self.wrap(exp_text, exp_prec, _PREC_ATOM),
            _PREC_POW,
        )


_TEXT = _Printer(latex=False)
_LATEX = _Printer(latex=True)
_LATEX_OPS = {"=": "=", "!=": r"\neq", "<": "<", "<=": r"\le", ">": ">", ">=": r"\ge"}
_BRACKETS = {
    "paren": (("(", ")"), (r"\left(", r"\right)")),
    "brace": (("{", "}"), (r"\left\{", r"\right\}")),
    "bracket": (("[", "]"), (r"\left[", r"\right]")),
}


def _render(value: MathValue, printer: _Printer) -> str:
    if isinstance(value, ExprValue):
        return printer.expr(value.expr)[0]
    if isinstance(value, RelationValue):
        op = _LATEX_OPS[value.op] if printer.latex else value.op
        return f"{printer.expr(value.lhs)[0]} {op} {printer.expr(value.rhs)[0]}"
    if isinstance(value, SequenceValue):
        rows = matrix_rows(value)
        if rows is not None and printer.latex:
            body = r" \\ ".join(" & ".join(printer.expr(e)[0] for e in row) for row in rows)
            return rf"\begin{{bmatrix}}{body}\end{{bmatrix}}"
        inner = ", ".join(_render(item, printer) for item in value.items)
        brackets = _BRACKETS.get(value.bracket)
        if brackets is None:
            return inner
        opening, closing = brackets[1] if printer.latex else brackets[0]
        return f"{opening}{inner}{closing}"
    if isinstance(value, TextValue):
        return rf"\text{{{value.text}}}" if printer.latex else value.text
    if isinstance(value, FactValue):
        op = geometry.FACT_LATEX[value.kind] if printer.latex else geometry.FACT_GLYPHS[value.kind]
        return f"{printer.expr(value.lhs)[0]} {op} {printer.expr(value.rhs)[0]}"
    raise TypeError(f"not a MathValue: {value!r}")


def matrix_rows(value: SequenceValue) -> list[list[Any]] | None:
    """`[[1, 2], [3, 4]]` — a bracket list of equal-length bracket lists of
    expressions — is a matrix (Class 12, D106)."""
    if value.bracket != "bracket" or not value.items:
        return None
    rows: list[list[Any]] = []
    for item in value.items:
        if not isinstance(item, SequenceValue) or item.bracket != "bracket":
            return None
        if not all(isinstance(e, ExprValue) for e in item.items):
            return None
        rows.append([e.expr for e in item.items if isinstance(e, ExprValue)])
    if len({len(r) for r in rows}) != 1:
        return None
    return rows


def render_text(value: MathValue) -> str:
    return _render(value, _TEXT)


def render_latex(value: MathValue) -> str:
    return _render(value, _LATEX)
