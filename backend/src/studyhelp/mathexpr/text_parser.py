"""Restricted infix grammar → `MathValue`, for text that is *not* a
student's step submission:

1. authored milestone expressions in problem fixtures (`"2x + 3 = 7"`),
2. math spans the leakage filter v2 pulls out of LLM drafts,
3. tests.

Student steps for Classes 6–12 arrive as MathJSON from the MathLive editor
(`mathjson.py`) — never as free text to parse (ARCHITECTURE.md D12,
restored for 6–12 by D87). This is a hand-written recursive-descent parser
over a closed grammar, not `sympy.parse_expr` (which `eval`s generated
code — rejected for the same reason D24 rejected evaluating seeded formula
strings). Anything outside the grammar raises `ValueError`.

Grammar (lowest to highest precedence)::

    top      := relation ("," relation)*
    relation := additive (relop additive)?
    additive := term (("+" | "-") term)*
    term     := unary (("*" | "/" | <implicit>) unary)*
    unary    := ("-" | "+") unary | power
    power    := postfix ("^" unary)?
    postfix  := atom "!"*
    atom     := NUMBER | MIXED | SYMBOL | CONST | FUNC "(" args ")"
              | "√" atom | "(" top ")" | "{" top "}" | "[" top "]" | "|" additive "|"
              | "△" POINTS

A relation may also be a geometric fact (`AB ∥ CD`, `AB ⊥ CD`,
`△ABC ≅ △DEF`, `△ABC ~ △DEF` — D102); `AB` is the segment (the product
of its two points), `∠ABC` an angle.

Implicit multiplication covers `2x`, `2(x+1)`, `(a)(b)`, `xy`; a mixed
number is `3 1/2` (whitespace-separated whole and simple fraction).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from studyhelp.mathexpr import builders, geometry
from studyhelp.mathexpr.limits import MAX_SOURCE_CHARS, check_limits
from studyhelp.mathexpr.symbols import (
    GREEK_NAMES,
    UNICODE_TO_NAME,
    UNIT_VECTOR_GLYPHS,
    UNIT_VECTORS,
    angle_symbol_name,
    canonical_greek,
)
from studyhelp.mathexpr.values import (
    ExprValue,
    FactValue,
    MathValue,
    RelationOp,
    RelationValue,
    SequenceBracket,
    SequenceValue,
    symbol,
)

_RELOPS: dict[str, RelationOp] = {
    "=": "=",
    "!=": "!=",
    "≠": "!=",
    "<": "<",
    "<=": "<=",
    "≤": "<=",
    ">": ">",
    ">=": ">=",
    "≥": ">=",
}
_NORMALIZE = {
    "−": "-",
    "–": "-",
    "×": "*",
    "·": "*",
    "÷": "/",
    "**": "^",
}
_ANGLE_RE = re.compile(r"∠\s*([A-Z]{1,3})(?![A-Za-z])")
_TRIANGLE_RE = re.compile(r"[△∆]\s*([A-Z]{3})(?![A-Za-z])")
_MIXED_RE = re.compile(r"(\d+)\s+(\d+)\s*/\s*(\d+)(?![\d.])")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?|\.\d+")
_WORD_RE = re.compile(r"[A-Za-z]+")
_TWO_CHAR_OPS = ("<=", ">=", "!=")
_ONE_CHAR_OPS = set("+-*/^(){}[],=<>!√|≤≥≠π°") | set(geometry.GLYPH_FACTS)


@dataclass(frozen=True)
class _Token:
    kind: str  # NUM, MIXED, SYM, CONST, FUNC, OP
    text: str
    value: Any = None


def _tokenize(source: str) -> list[_Token]:
    text = source
    for raw, replacement in _NORMALIZE.items():
        text = text.replace(raw, replacement)
    for greek, name in UNICODE_TO_NAME.items():
        text = text.replace(greek, f" {name} ")
    for name, glyph in UNIT_VECTOR_GLYPHS.items():
        text = text.replace(glyph, f" {name} ")
    text = text.replace("⁻¹", "^-1").replace("²", "^2").replace("³", "^3")
    tokens: list[_Token] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        tri = _TRIANGLE_RE.match(text, i)
        if tri:
            tokens.append(_Token("TRI", tri.group(1)))
            i = tri.end()
            continue
        angle = _ANGLE_RE.match(text, i)
        if angle:
            tokens.append(_Token("SYM", angle_symbol_name(angle.group(1))))
            i = angle.end()
            continue
        mixed = _MIXED_RE.match(text, i)
        if mixed:
            whole, num, den = (int(g) for g in mixed.groups())
            tokens.append(_Token("MIXED", mixed.group(0), (whole, num, den)))
            i = mixed.end()
            continue
        number = _NUMBER_RE.match(text, i)
        if number:
            tokens.append(_Token("NUM", number.group(0)))
            i = number.end()
            continue
        word = _WORD_RE.match(text, i)
        if word:
            tokens.extend(_word_tokens(word.group(0)))
            i = word.end()
            continue
        two = text[i : i + 2]
        if two in _TWO_CHAR_OPS:
            tokens.append(_Token("OP", two))
            i += 2
            continue
        if ch in _ONE_CHAR_OPS:
            if ch == "π":
                tokens.append(_Token("CONST", "pi"))
            else:
                tokens.append(_Token("OP", ch))
            i += 1
            continue
        raise ValueError(f"unexpected character '{ch}'")
    return tokens


def _word_tokens(word: str) -> list[_Token]:
    # Greek is case-sensitive (delta vs Delta); function names are not.
    greek = canonical_greek(word)
    if greek is not None and (word in GREEK_NAMES or greek != word):
        return [_Token("SYM", greek)]
    if word in UNIT_VECTORS:
        return [_Token("SYM", word)]
    lowered = word.lower()
    if lowered in builders.FUNCTION_NAMES:
        return [_Token("FUNC", lowered)]
    if lowered == "pi":
        return [_Token("CONST", "pi")]
    if lowered == "infinity":
        return [_Token("CONST", "infinity")]
    if lowered in GREEK_NAMES:
        return [_Token("SYM", lowered)]
    # A run of letters that isn't a known name is implicit multiplication
    # of single-letter symbols: "xy" -> x*y. "e" and "i" are constants.
    out: list[_Token] = []
    for letter in word:
        if letter in ("e", "i"):
            out.append(_Token("CONST", letter))
        else:
            out.append(_Token("SYM", letter))
    return out


class _Parser:
    def __init__(self, tokens: list[_Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> _Token | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> _Token:
        token = self.peek()
        if token is None:
            raise ValueError("unexpected end of input")
        self.pos += 1
        return token

    def accept_op(self, *ops: str) -> str | None:
        token = self.peek()
        if token is not None and token.kind == "OP" and token.text in ops:
            self.pos += 1
            return token.text
        return None

    def expect_op(self, op: str) -> None:
        if self.accept_op(op) is None:
            raise ValueError(f"expected '{op}'")

    # top := relation ("," relation)*
    def parse_top(self, bracket: SequenceBracket = "none") -> MathValue:
        items = [self.parse_relation()]
        while self.accept_op(","):
            items.append(self.parse_relation())
        if len(items) == 1 and bracket == "none":
            return items[0]
        return SequenceValue(items=tuple(items), bracket=bracket)

    def parse_relation(self) -> MathValue:
        lhs = self.parse_additive()
        token = self.peek()
        if token is not None and token.kind == "OP" and token.text in _RELOPS:
            self.pos += 1
            rhs = self.parse_additive()
            follow = self.peek()
            if follow is not None and follow.kind == "OP" and follow.text in _RELOPS:
                raise ValueError("chained relations are not supported")
            return RelationValue(lhs=_expr(lhs), op=_RELOPS[token.text], rhs=_expr(rhs))
        if token is not None and token.kind == "OP" and token.text in geometry.GLYPH_FACTS:
            self.pos += 1
            rhs = self.parse_additive()
            follow = self.peek()
            if follow is not None and follow.kind == "OP" and follow.text in geometry.GLYPH_FACTS:
                raise ValueError("chained relations are not supported")
            kind = geometry.GLYPH_FACTS[token.text]
            return geometry.make_fact(kind, _expr(lhs), _expr(rhs))
        return lhs if isinstance(lhs, SequenceValue) else ExprValue(_expr(lhs))

    def parse_additive(self) -> Any:
        first = self.parse_term()
        terms = [first]
        while True:
            op = self.accept_op("+", "-")
            if op is None:
                break
            term = _expr(self.parse_term())
            terms.append(term if op == "+" else builders.neg(term))
        if len(terms) == 1:
            return first
        return builders.add(*(_expr(t) for t in terms))

    def parse_term(self) -> Any:
        first = self.parse_unary()
        factors = [first]
        while True:
            op = self.accept_op("*", "/")
            if op == "*":
                factors.append(_expr(self.parse_unary()))
            elif op == "/":
                denominator = _expr(self.parse_unary())
                if denominator == 0:
                    raise ValueError("division by zero")
                # `/` binds to the factor before it: `8/4 * 4/7` is a product
                # of two fractions — the same tree MathLive sends
                # (`Multiply(Divide, Divide)`), so authored milestones and
                # student input agree on literal form (D100).
                factors[-1] = builders.div(_expr(factors[-1]), denominator)
            elif self._starts_implicit_factor():
                factors.append(_expr(self.parse_unary()))
            else:
                break
        if len(factors) == 1:
            return factors[0]
        return builders.mul(*(_expr(f) for f in factors))

    def _starts_implicit_factor(self) -> bool:
        token = self.peek()
        if token is None:
            return False
        if token.kind in ("SYM", "CONST", "FUNC"):
            return True
        # NUM/MIXED directly after a factor ("2 3", "x 2") is ambiguous —
        # not treated as multiplication.
        return token.kind == "OP" and token.text in ("(", "√")

    def parse_unary(self) -> Any:
        op = self.accept_op("-", "+")
        if op == "-":
            return builders.neg(_expr(self.parse_unary()))
        if op == "+":
            return self.parse_unary()
        return self.parse_power()

    def parse_power(self) -> Any:
        base = self.parse_postfix()
        if self.accept_op("^"):
            exponent = _expr(self.parse_unary())
            return builders.power(_expr(base), exponent)
        return base

    def parse_postfix(self) -> Any:
        atom = self.parse_atom()
        while True:
            if self.accept_op("!"):
                atom = builders.function("factorial", _expr(atom))
            elif self.accept_op("°"):
                atom = builders.degrees(_expr(atom))
            else:
                return atom

    def parse_atom(self) -> Any:
        token = self.take()
        if token.kind == "NUM":
            return builders.number(token.text)
        if token.kind == "MIXED":
            whole, num, den = token.value
            return builders.mixed(whole, num, den)
        if token.kind == "SYM":
            return symbol(token.text)
        if token.kind == "TRI":
            return geometry.triangle(token.text)
        if token.kind == "CONST":
            return builders.CONSTANTS[token.text]
        if token.kind == "FUNC":
            return self._parse_function_call(token.text)
        if token.kind == "OP":
            if token.text == "√":
                return builders.sqrt(_expr(self.parse_postfix()))
            if token.text == "(":
                inner = self.parse_top(bracket="paren")
                self.expect_op(")")
                return _unwrap_single(inner)
            if token.text == "{":
                inner = self.parse_top(bracket="brace")
                self.expect_op("}")
                return inner
            if token.text == "[":
                inner = self.parse_top(bracket="bracket")
                self.expect_op("]")
                return _unwrap_single(inner)
            if token.text == "|":
                inner = _expr(self.parse_additive())
                self.expect_op("|")
                return builders.function("abs", inner)
        raise ValueError(f"unexpected token '{token.text}'")

    def _parse_function_call(self, name: str) -> Any:
        # `sin^-1 x` is inverse sine (NCERT notation); `sin^2 x` is (sin x)^2.
        if self.accept_op("^"):
            exponent = _expr(self.parse_unary())
            if exponent == -1 and name in builders.INVERSE_TRIG:
                return self._parse_function_call(builders.INVERSE_TRIG[name])
            return builders.power(self._parse_function_call(name), exponent)
        if not self.accept_op("("):
            # `sin x`, `sqrt 9`: the function applies to the next power.
            return builders.function(name, _expr(self.parse_power()))
        args = [_expr(self.parse_additive())]
        while self.accept_op(","):
            args.append(_expr(self.parse_additive()))
        self.expect_op(")")
        return builders.function(name, *args)


def _unwrap_single(value: MathValue) -> Any:
    """`(x + 1)` is grouping, not a 1-tuple."""
    if isinstance(value, SequenceValue):
        if len(value.items) == 1:
            return _unwrap_single(value.items[0])
        return value
    if isinstance(value, ExprValue):
        return value.expr
    raise ValueError("a relation can't appear inside an expression")


def _expr(node: Any) -> Any:
    if isinstance(node, SequenceValue | RelationValue | FactValue):
        raise ValueError("a list or relation can't appear inside an expression")
    if isinstance(node, ExprValue):
        return node.expr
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


def parse_text(source: str) -> MathValue:
    """Parse authored/LLM math text. Raises `ValueError` on anything
    outside the grammar or over the size limits."""
    if len(source) > MAX_SOURCE_CHARS:
        raise ValueError("math text too long")
    tokens = _tokenize(source)
    if not tokens:
        raise ValueError("empty math text")
    parser = _Parser(tokens)
    value = parser.parse_top()
    if parser.peek() is not None:
        raise ValueError(f"unexpected trailing '{parser.peek().text}'")  # type: ignore[union-attr]
    if not isinstance(value, ExprValue | RelationValue | SequenceValue | FactValue):
        value = ExprValue(_expr(value))
    return _check(value)


def parse_text_expr(source: str) -> Any:
    """Convenience for callers that need a bare sympy expression."""
    value = parse_text(source)
    if not isinstance(value, ExprValue):
        raise ValueError(f"'{source}' is not a single expression")
    return value.expr
