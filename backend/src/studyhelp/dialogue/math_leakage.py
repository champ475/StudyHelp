"""Math-aware answer-leakage detection for Classes 6–12 (leakage filter
v2, ARCHITECTURE.md D90). Extends — never replaces — the deterministic
gate in `leakage_filter.py` (D8): v1's integer/word/symbol matching stays
exactly as it was for every Class 5 step type, and this module adds what
v1 structurally cannot see:

- non-integer numbers in any written form — `7/2`, `3.5`, `3 1/2`,
  `\\frac{7}{2}`, "seven halves" all reveal the same protected value;
- expressions and equations — `2x + 6`, `x = 7/2`, `(1, -2)` — matched
  by *mathematical equivalence* (`mathexpr.equivalence`), not substring;
- maths written as LaTeX inside `$...$`, which the D89 prompts ask
  Classes 6–12 to use.

Matching rules (each chosen to stay deterministic and to over-protect
only where the answer is genuinely revealed):

- **Numeric protected value** → leaks if that exact rational appears as a
  literal number anywhere in the message (in any notation) — unless the
  same number is already *visible* in the problem (`2x + 3 = 7` has
  answer `x = 2`; "look at the 2 in front of x" must stay sayable). A
  visible number still leaks inside a solved line (`x = 2`, caught by the
  relation rule below). Computed spans like `3 + 1/2` are *not*
  evaluated: restating the problem's own arithmetic (`5 - 3`) must not
  count as stating its answer.
- **Symbolic expression** → leaks if some span is equivalent to it *and*
  satisfies the milestone's form constraints. The form is what makes a
  simplification milestone "the answer" — restating the problem's own
  unsimplified expression is equivalent but not in the target form.
- **Relation** → leaks if a span matches it side-for-side, or if a span is
  a solved-for-a-variable line with the same solution set (stating the
  solution jumps ahead regardless of which line is protected). The solved
  side's value is also protected as a number.
- **Tuple / set** → leaks if a span is an equivalent tuple / set.
- **Proof statement** (D102) → leaks if a span states the same claim
  (`geometry.statements_equivalent`: `BA = DC` for `AB = CD`, `△CDA ≅
  △ABC` for `△ABC ≅ △CDA`), whether written with symbols, LaTeX, or in
  words ("triangle ABC is congruent to triangle CDA").
- **Word answer** → left to v1 (word-boundary match).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

import sympy

from studyhelp.mathexpr.builders import is_degrees
from studyhelp.mathexpr.equivalence import (
    exactify,
    exprs_equivalent,
    relation_sides_match,
    relations_equivalent,
    values_equivalent,
)
from studyhelp.mathexpr.forms import failed_forms
from studyhelp.mathexpr.geometry import is_geometric, statements_equivalent
from studyhelp.mathexpr.symbols import GREEK_NAMES, UNICODE_TO_NAME
from studyhelp.mathexpr.text_parser import parse_text
from studyhelp.mathexpr.values import (
    ExprValue,
    FactValue,
    MathValue,
    RelationValue,
    SequenceValue,
    TextValue,
)


@dataclass(frozen=True)
class ProtectedMath:
    value: MathValue
    forms: tuple[str, ...] = field(default=())

    @classmethod
    def from_text(cls, text: str, forms: Iterable[str] = ()) -> ProtectedMath:
        return cls(value=parse_text(text), forms=tuple(forms))


# --- LaTeX → grammar text ---------------------------------------------------

_LATEX_DELIMITED = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]", re.DOTALL)
_FRAC = re.compile(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
_SQRT = re.compile(r"\\sqrt\s*\{([^{}]*)\}")
_OVERLINE = re.compile(r"\\overline\s*\{([A-Z]{2})\}")
_POWER_GROUP = re.compile(r"\^\s*\{([^{}]*)\}")
_LATEX_WORDS = {
    r"\cdot": "*",
    r"\times": "*",
    r"\div": "/",
    r"\le": "<=",
    r"\leq": "<=",
    r"\ge": ">=",
    r"\geq": ">=",
    r"\ne": "!=",
    r"\neq": "!=",
    r"\pi": "pi",
    r"\parallel": "∥",
    r"\perp": "⊥",
    r"\cong": "≅",
    r"\sim": "~",
    r"\triangle": "△",
    r"\angle": "∠",
    r"\left": "",
    r"\right": "",
    r"\,": " ",
    r"\;": " ",
    r"\!": "",
}


_LATEX_PRE = {
    r"^{\circ}": "°",
    r"^\circ": "°",
    r"\degree": "°",
    r"\operatorname{cosec}": r"\cosec ",
    r"\mathrm{cosec}": r"\cosec ",
}


def latex_to_text(latex: str) -> str:
    """Best-effort conversion of the small LaTeX subset an LLM tutor writes
    (fractions, roots, powers, a few operators) into the restricted text
    grammar. Only ever applied to LLM output, never to student input."""
    text = latex
    # Degrees and NCERT's cosec before the generic rewrites below would
    # turn `^{\circ}` into a power of the letters c·i·r·c (D97).
    for raw, replacement in _LATEX_PRE.items():
        text = text.replace(raw, replacement)
    text = _OVERLINE.sub(r"\1", text)  # \overline{AB} is the segment AB (D102)
    for _ in range(4):  # nested \frac{\frac{..}{..}}{..}
        updated = _FRAC.sub(r"((\1)/(\2))", text)
        updated = _SQRT.sub(r"sqrt(\1)", updated)
        updated = _POWER_GROUP.sub(r"^(\1)", updated)
        if updated == text:
            break
        text = updated
    for word, replacement in sorted(_LATEX_WORDS.items(), key=lambda kv: -len(kv[0])):
        text = re.sub(re.escape(word) + r"(?![A-Za-z])", replacement, text)
    text = re.sub(r"\\([A-Za-z]+)", r"\1", text)  # \sin -> sin
    return text.replace("{", "(").replace("}", ")")


def _with_latex_converted(message: str) -> str:
    def convert(match: re.Match[str]) -> str:
        body = next(group for group in match.groups() if group is not None)
        return " " + latex_to_text(body) + " "

    return _LATEX_DELIMITED.sub(convert, message)


# --- numbers -------------------------------------------------------------------

_NUMBER_TOKEN = re.compile(
    r"(?<![\w.])(?P<mixed>\d+\s+\d+\s*/\s*\d+)(?![\d.])"
    r"|(?<![\w.])\(?(?P<frac>-?\d+(?:\.\d+)?)\)?\s*/\s*\(?(?P<den>\d+(?:\.\d+)?)\)?(?![\d.])"
    r"|(?P<dec>-?\d*\.\d+)"
    r"|(?P<int>-?\d+)"
)

_UNITS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}
_TENS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
_DENOMINATORS = {
    "half": 2,
    "halves": 2,
    "third": 3,
    "thirds": 3,
    "quarter": 4,
    "quarters": 4,
    "fourth": 4,
    "fourths": 4,
    "fifth": 5,
    "fifths": 5,
    "sixth": 6,
    "sixths": 6,
    "seventh": 7,
    "sevenths": 7,
    "eighth": 8,
    "eighths": 8,
    "ninth": 9,
    "ninths": 9,
    "tenth": 10,
    "tenths": 10,
}
_WORD = re.compile(r"[a-z]+(?:-[a-z]+)?")


def _word_integer(word: str) -> int | None:
    if word in _UNITS:
        return _UNITS[word]
    if word in _TENS:
        return _TENS[word]
    if "-" in word:
        tens, _, unit = word.partition("-")
        if tens in _TENS and unit in _UNITS and 0 < _UNITS[unit] < 10:
            return _TENS[tens] + _UNITS[unit]
    return None


def _number_words(message: str) -> list[Fraction]:
    """Spelled-out integers 0–99 and simple fractions ("three halves",
    "a quarter", "two and a half")."""
    words = _WORD.findall(message.lower())
    found: list[Fraction] = []
    i = 0
    while i < len(words):
        value = _word_integer(words[i])
        article = words[i] in ("a", "an", "one")
        if value is None and not article:
            i += 1
            continue
        numerator = 1 if value is None else value
        nxt = words[i + 1] if i + 1 < len(words) else ""
        if nxt in _DENOMINATORS:
            found.append(Fraction(numerator, _DENOMINATORS[nxt]))
            i += 2
            continue
        if (
            value is not None
            and nxt == "and"
            and i + 3 < len(words)
            and words[i + 2] in ("a", "an", "one")
            and words[i + 3] in _DENOMINATORS
        ):
            found.append(value + Fraction(1, _DENOMINATORS[words[i + 3]]))
            i += 4
            continue
        if value is not None:
            found.append(Fraction(value))
        i += 1
    return found


_PERCENT = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:%|\\%|per ?cent)", re.IGNORECASE)


def extract_numbers(message: str) -> list[Fraction]:
    text = _with_latex_converted(message)
    # "40%" is the value 2/5 — the editor itself sends 45% as 0.45 (D101).
    numbers: list[Fraction] = [Fraction(m.group(1)) / 100 for m in _PERCENT.finditer(message)]
    for match in _NUMBER_TOKEN.finditer(text):
        try:
            if match.group("mixed"):
                whole, _, fraction = match.group("mixed").strip().partition(" ")
                num, _, den = fraction.replace(" ", "").partition("/")
                numbers.append(Fraction(int(whole)) + Fraction(int(num), int(den)))
            elif match.group("frac") is not None:
                den = Fraction(match.group("den"))
                if den != 0:
                    numbers.append(Fraction(match.group("frac")) / den)
                # Each side of a fraction is also, separately, a number on
                # the page ("7/2" shows a 7) — v1's integer semantics.
                numbers.append(Fraction(match.group("frac")))
                numbers.append(Fraction(match.group("den")))
            elif match.group("dec") is not None:
                numbers.append(Fraction(match.group("dec")))
            else:
                numbers.append(Fraction(int(match.group("int"))))
        except (ValueError, ZeroDivisionError):
            continue
    return numbers + _number_words(message)


# --- math spans ------------------------------------------------------------------

_MATH_TOKEN = re.compile(
    r"^[0-9A-Za-z.+\-*/^()=<>!,{}\[\]|√π×÷−·°⁻¹²³∠∥⊥≅~△∆îĵ\u0302"
    + "".join(UNICODE_TO_NAME)
    + r"]+$"
)
_FUNCTION_WORDS = (
    frozenset({"sin", "cos", "tan", "cot", "sec", "csc", "cosec", "log", "ln", "sqrt", "pi"})
    | frozenset({"arcsin", "arccos", "arctan", "arccot", "arcsec", "arccosec", "arccsc"})
    | frozenset(name.lower() for name in GREEK_NAMES)
)
"""Letter runs that are maths, not English, inside an LLM draft — function
names and Greek letters, so `2 theta` or a LaTeX sine of theta is checked
(D97)."""
_OPERATOR = re.compile(r"[+\-*/^=<>√×÷−·∥⊥≅~]|\d[A-Za-z]|[A-Za-z]\d")


def _is_math_token(token: str) -> bool:
    if not _MATH_TOKEN.match(token):
        return False
    letters = re.findall(r"[A-Za-z]+", token)
    # A real English word ("the", "answer") is not maths; a short letter
    # run glued to digits/operators ("xy" inside "2xy") is a variable product.
    # Capital runs of 2–3 letters are points: a segment `AB`, a triangle
    # `ABC` (D102).
    return not any(
        len(run) > 1
        and run.lower() not in _FUNCTION_WORDS
        and not (run.isupper() and len(run) <= 3)
        and (token.isalpha() or len(run) > 3)
        for run in letters
    )


_GEOMETRY_WORDS = (
    (re.compile(r"\btriangles?\s+(?=[A-Z]{3}\b)", re.IGNORECASE), "△"),
    (re.compile(r"\bangles?\s+(?=[A-Z]{1,3}\b)", re.IGNORECASE), "∠"),
    (re.compile(r"\b(?:is|are)\s+congruent\s+to\b", re.IGNORECASE), "≅"),
    (re.compile(r"\b(?:is|are)\s+similar\s+to\b", re.IGNORECASE), "~"),
    (re.compile(r"\b(?:is|are)\s+parallel\s+to\b", re.IGNORECASE), "∥"),
    (re.compile(r"\b(?:is|are)\s+perpendicular\s+to\b", re.IGNORECASE), "⊥"),
    (re.compile(r"\b(?:is|are)\s+equal\s+to\b", re.IGNORECASE), "="),
)
"""Proof statements written out in words — "triangle ABC is congruent to
triangle CDA" states `△ABC ≅ △CDA` as surely as the symbols do (D102)."""


def _geometry_words_to_symbols(text: str) -> str:
    for pattern, replacement in _GEOMETRY_WORDS:
        text = pattern.sub(replacement, text)
    return re.sub(r"([△∠])\s+", r"\1", text)


def extract_math_spans(message: str) -> list[MathValue]:
    """Maximal runs of math-looking tokens (after LaTeX conversion) that
    parse in the restricted grammar. Unparseable runs are skipped — this
    is a detector over LLM prose, so a miss here is caught by v1's number
    matching where it matters most."""
    text = _geometry_words_to_symbols(_with_latex_converted(message))
    tokens = text.split()
    spans: list[str] = []
    current: list[str] = []
    depth = 0
    for raw in tokens:
        token = raw.lstrip("\"'")
        opened = depth + token.count("(") + token.count("[") + token.count("{")
        closed = token.count(")") + token.count("]") + token.count("}")
        inside_brackets = opened - closed > 0
        # A comma inside an open bracket belongs to a tuple/set — "(3, -4)"
        # must stay one span; at depth 0 trailing punctuation ends it.
        stripped = token if inside_brackets else token.rstrip(".,;:?!\"'")
        trailing = stripped != token
        if stripped and _is_math_token(stripped):
            current.append(stripped)
            depth = max(0, opened - closed)
            if trailing:
                spans.append(" ".join(current))
                current = []
                depth = 0
        else:
            if current:
                spans.append(" ".join(current))
            current = []
            depth = 0
    if current:
        spans.append(" ".join(current))

    values: list[MathValue] = []
    for span in spans:
        if not (_OPERATOR.search(span) or len(span) == 1):
            continue
        try:
            values.append(parse_text(span))
        except ValueError:
            # Prose dashes and trailing operators ("5/6 - check it") glue
            # onto a span; retry with dangling operators trimmed (D109).
            trimmed = span.strip(" +-*/=<>×÷−·")
            if trimmed and trimmed != span:
                try:
                    values.append(parse_text(trimmed))
                except ValueError:
                    continue
    return values


# --- leakage decision ------------------------------------------------------------------


def _as_fraction(expr: Any) -> Fraction | None:
    try:
        exact = exactify(expr)
    except (TypeError, ValueError, ArithmeticError):
        return None
    if isinstance(exact, sympy.Rational):
        return Fraction(int(exact.p), int(exact.q))
    return None


def _solved_value(relation: RelationValue) -> Any | None:
    if relation.op != "=":
        return None
    for side, other in ((relation.lhs, relation.rhs), (relation.rhs, relation.lhs)):
        if isinstance(side, sympy.Symbol) and side not in other.free_symbols:
            return other
    return None


def protected_numbers(protected: Sequence[ProtectedMath]) -> set[Fraction]:
    numbers: set[Fraction] = set()
    for item in protected:
        value = item.value
        if isinstance(value, SequenceValue):
            # A root set / solution pair: each number is the answer too —
            # "the roots are 2 and 3" gives away {2, 3} (D104).
            numbers |= protected_numbers([ProtectedMath(value=v) for v in value.items])
            continue
        expr = None
        if isinstance(value, ExprValue) and not value.expr.free_symbols:
            expr = value.expr
        elif isinstance(value, RelationValue):
            expr = _solved_value(value)
        if expr is not None and not expr.free_symbols:
            # An angle answer like 45° evaluates to π/4 — not a rational, so
            # protect the degree count itself ("45 degrees" leaks it) (D97).
            degree_count = is_degrees(expr)
            if degree_count is not None:
                expr = degree_count
            fraction = _as_fraction(expr)
            if fraction is not None:
                numbers.add(fraction)
    return numbers


def _span_candidates(span: MathValue) -> list[MathValue]:
    if isinstance(span, RelationValue):
        return [span, ExprValue(span.lhs), ExprValue(span.rhs)]
    return [span]


def _span_reveals(span: MathValue, item: ProtectedMath) -> bool:
    target = item.value
    if isinstance(target, FactValue):
        return statements_equivalent(span, target)
    if (
        isinstance(target, RelationValue)
        and isinstance(span, RelationValue)
        and is_geometric(target)
        and statements_equivalent(span, target)
    ):
        return True
    if isinstance(target, ExprValue) and (target.expr.free_symbols or item.forms):
        for candidate in _span_candidates(span):
            if (
                isinstance(candidate, ExprValue)
                and exprs_equivalent(candidate.expr, target.expr).equivalent
                and not failed_forms(candidate, list(item.forms))
            ):
                return True
        return False
    if isinstance(target, RelationValue) and isinstance(span, RelationValue):
        if relation_sides_match(span, target):
            return True
        solved = _solved_value(span)
        return bool(solved is not None and relations_equivalent(span, target).equivalent)
    if isinstance(target, SequenceValue) and isinstance(span, SequenceValue):
        ordered = target.bracket != "brace"
        return values_equivalent(span, target, ordered=ordered).equivalent
    return False


def visible_numbers_in(texts: Iterable[str]) -> frozenset[Fraction]:
    """Every number literally shown to the student (problem statement,
    given values, their own submitted lines)."""
    found: set[Fraction] = set()
    for text in texts:
        found.update(extract_numbers(text))
    return frozenset(found)


def contains_math_leakage(
    message: str,
    protected: Sequence[ProtectedMath],
    *,
    visible_numbers: frozenset[Fraction] = frozenset(),
) -> bool:
    if not protected:
        return False
    numbers = protected_numbers(protected) - visible_numbers
    if numbers and numbers.intersection(extract_numbers(message)):
        return True
    structural = [
        p
        for p in protected
        if not isinstance(p.value, TextValue)
        # A plain number is handled by number matching above — unless the
        # milestone has a form (`5/6` *in lowest terms*): then the question's
        # own `10/12` makes the value "visible", and only a structural check
        # (same value AND in the form) tells restating it from answering (D109).
        and not (isinstance(p.value, ExprValue) and not p.value.expr.free_symbols and not p.forms)
    ]
    if not structural:
        return False
    spans = extract_math_spans(message)
    return any(_span_reveals(span, item) for span in spans for item in structural)


def protected_math_display(protected: Sequence[ProtectedMath]) -> list[str]:
    """Human-readable strings for `GenerateRequest.protected_values`, so the
    model is told the exact things it must not write (D66), in the same
    notation the gate checks."""
    from studyhelp.mathexpr.render import render_text

    shown: list[str] = []
    for item in protected:
        shown.append(render_text(item.value))
        if isinstance(item.value, RelationValue):
            solved = _solved_value(item.value)
            if solved is not None:
                shown.append(render_text(ExprValue(solved)))
    return list(dict.fromkeys(shown))
