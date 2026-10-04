"""Grade-agnostic math core for Classes 6–12 (ARCHITECTURE.md D87/D88):
typed math values, a restricted text grammar for authored/LLM text, a
whitelisted MathJSON converter for student input, three-valued
equivalence, form constraints and rendering. No module here ever calls
`eval`, `sympy.parse_expr` or `sympy.sympify` on untrusted text."""

from studyhelp.mathexpr.equivalence import (
    Equivalence,
    Verdict,
    exprs_equivalent,
    relation_sides_match,
    relations_equivalent,
    values_equivalent,
)
from studyhelp.mathexpr.forms import failed_forms, satisfies
from studyhelp.mathexpr.mathjson import from_mathjson
from studyhelp.mathexpr.render import render_latex, render_text
from studyhelp.mathexpr.text_parser import parse_text, parse_text_expr
from studyhelp.mathexpr.values import (
    ExprValue,
    FactValue,
    MathValue,
    RelationValue,
    SequenceValue,
    TextValue,
)

__all__ = [
    "Equivalence",
    "ExprValue",
    "FactValue",
    "MathValue",
    "RelationValue",
    "SequenceValue",
    "TextValue",
    "Verdict",
    "exprs_equivalent",
    "failed_forms",
    "from_mathjson",
    "parse_text",
    "parse_text_expr",
    "relation_sides_match",
    "relations_equivalent",
    "render_latex",
    "render_text",
    "satisfies",
    "values_equivalent",
]
