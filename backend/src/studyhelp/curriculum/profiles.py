"""Grade-band profiles: everything that used to be hardcoded as "Class 5 /
10-year-old" now comes from here (ARCHITECTURE.md D89).

Four bands, matching where NCERT's own register and notation shift:

- `primary` (Class 5) — the existing tuned behavior, byte-for-byte: the
  persona text, the FK ceiling of 5.0 and the reader phrase reproduce
  exactly what Class 5 shipped with, so its golden suites, calibration
  artifact (D86) and live behavior don't move.
- `middle` (Classes 6–8) — letter-numbers, integers, exponents appear;
  maths words are introduced, explained in everyday words.
- `secondary` (Classes 9–10) — correct terminology expected, proofs begin.
- `senior` (Classes 11–12) — board-exam register, precise notation.

The readability ceiling tracks the student's class (capped at 10): a
Flesch-Kincaid grade *at* the student's own grade, with the band's
technical vocabulary excluded from the syllable count (`readability_gate`),
so "polynomial" doesn't fail a Class 9 message the way it rightly would a
Class 5 one.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from studyhelp.mathexpr.mathjson import (
    ALGEBRA_HEADS,
    ARITHMETIC_HEADS,
    SECONDARY_HEADS,
    SENIOR_HEADS,
)

Band = Literal["primary", "middle", "secondary", "senior"]

MIN_CLASS = 5
MAX_CLASS = 12

_MIDDLE_VOCABULARY = (
    "expression",
    "expressions",
    "variable",
    "variables",
    "equation",
    "equations",
    "fraction",
    "fractions",
    "denominator",
    "denominators",
    "numerator",
    "numerators",
    "integer",
    "integers",
    "negative",
    "positive",
    "decimal",
    "decimals",
    "percentage",
    "multiple",
    "multiples",
    "perimeter",
    "exponent",
    "exponents",
    "coefficient",
    "coefficients",
    "proportion",
    "proportional",
    "quadrilateral",
    "quadrilaterals",
    "parallelogram",
    "triangle",
    "triangles",
    "rectangle",
    "operation",
    "multiply",
    "multiplying",
    "multiplication",
    "division",
    "dividing",
    "subtraction",
    "subtracting",
    "addition",
    "simplify",
    "simplified",
    "distributive",
    "property",
)
_SECONDARY_VOCABULARY = _MIDDLE_VOCABULARY + (
    "polynomial",
    "polynomials",
    "coordinate",
    "coordinates",
    "quadratic",
    "probability",
    "trigonometry",
    "trigonometric",
    "hypotenuse",
    "perpendicular",
    "parallel",
    "theorem",
    "congruent",
    "similarity",
    "identity",
    "identities",
    "irrational",
    "rational",
    "progression",
    "arithmetic",
    "geometric",
    "proposition",
    "statistics",
    "circumference",
    "diameter",
    "factorise",
    "factorisation",
)
_GREEK_AND_TRIG_WORDS = (
    "alpha",
    "beta",
    "gamma",
    "delta",
    "theta",
    "lambda",
    "sigma",
    "omega",
    "sine",
    "cosine",
    "tangent",
    "cosec",
    "cosecant",
    "secant",
    "cotangent",
    "degrees",
    "radians",
)
"""Greek letter names and trig vocabulary are maths terms at Classes 9–12,
not reading difficulty (D97)."""
_SENIOR_VOCABULARY = _SECONDARY_VOCABULARY + _GREEK_AND_TRIG_WORDS + (
    "derivative",
    "derivatives",
    "differentiate",
    "differentiation",
    "integral",
    "integrals",
    "integration",
    "function",
    "functions",
    "matrix",
    "matrices",
    "determinant",
    "logarithm",
    "exponential",
    "continuous",
    "continuity",
    "permutation",
    "permutations",
    "combination",
    "combinations",
    "vector",
    "vectors",
    "inequality",
    "inequalities",
    "interval",
    "intervals",
    "domain",
    "relation",
    "binomial",
    "complex",
    "imaginary",
)


@dataclass(frozen=True)
class GradeProfile:
    band: Band
    student_class: int
    allowed_math_heads: frozenset[str]
    technical_vocabulary: tuple[str, ...]
    uses_latex: bool
    """Whether generated messages may write maths as `$...$` LaTeX for the
    frontend to render with KaTeX. Off for Class 5, whose messages are
    plain prose by construction."""

    @property
    def age(self) -> int:
        return self.student_class + 5

    @property
    def audience_phrase(self) -> str:
        return f"Class {self.student_class} student (about {self.age} years old)"

    @property
    def reader_phrase(self) -> str:
        article = "an" if self.age in (8, 11, 18) else "a"
        return f"{article} {self.age}-year-old"

    @property
    def readability_ceiling(self) -> float:
        return float(min(self.student_class, 10))


def band_for_class(student_class: int) -> Band:
    if not MIN_CLASS <= student_class <= MAX_CLASS:
        raise ValueError(f"class {student_class} is outside the supported range 5-12")
    if student_class == 5:
        return "primary"
    if student_class <= 8:
        return "middle"
    if student_class <= 10:
        return "secondary"
    return "senior"


_HEADS_BY_BAND: dict[Band, frozenset[str]] = {
    "primary": ARITHMETIC_HEADS,
    "middle": ALGEBRA_HEADS,
    "secondary": SECONDARY_HEADS,
    "senior": SENIOR_HEADS,
}
_VOCABULARY_BY_BAND: dict[Band, tuple[str, ...]] = {
    "primary": (),
    "middle": _MIDDLE_VOCABULARY,
    "secondary": _SECONDARY_VOCABULARY + _GREEK_AND_TRIG_WORDS,
    "senior": _SENIOR_VOCABULARY,
}


def profile_for_class(student_class: int) -> GradeProfile:
    band = band_for_class(student_class)
    return GradeProfile(
        band=band,
        student_class=student_class,
        allowed_math_heads=_HEADS_BY_BAND[band],
        technical_vocabulary=_VOCABULARY_BY_BAND[band],
        uses_latex=band != "primary",
    )


DEFAULT_CLASS = 5
"""The class assumed when nothing else says otherwise — every pre-scale-up
call site (and every Class 5 problem) resolves to the unchanged Class 5
behavior."""
