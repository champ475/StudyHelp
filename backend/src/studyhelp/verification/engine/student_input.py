"""Turning a submitted `StudentStep.fields` into a `MathValue` for the
engine verifier (ARCHITECTURE.md D91).

Math lines arrive as `{"mathjson": <non-canonical MathJSON>, "latex": ...}`
from the MathLive editor; only `mathjson` is ever read (`latex` is kept
for logging/display and never parsed — D12/D87). Word answers
(`short_answer`/`choice` nodes) arrive as `{"text": ...}`. Anything else
is malformed and fails closed.
"""

from __future__ import annotations

from typing import Any

from studyhelp.mathexpr.limits import MAX_SOURCE_CHARS
from studyhelp.mathexpr.mathjson import from_mathjson
from studyhelp.mathexpr.render import render_latex, render_text
from studyhelp.mathexpr.values import MathValue, TextValue


def parse_student_value(
    fields: dict[str, Any], *, allowed_heads: frozenset[str], text_allowed: bool
) -> MathValue:
    if "mathjson" in fields:
        return from_mathjson(fields["mathjson"], allowed_heads=allowed_heads)
    text = fields.get("text")
    if text_allowed and isinstance(text, str) and text.strip():
        if len(text) > MAX_SOURCE_CHARS:
            raise ValueError("answer too long")
        return TextValue(text.strip())
    raise ValueError("expected a math line from the editor")


def structured_fields(value: MathValue) -> dict[str, Any]:
    """The `VerifyResult.parsed_fields` shape downstream stages (classifier,
    LLM prompts, event log) read for an engine line: the literal form the
    student wrote, as grammar text and LaTeX."""
    if isinstance(value, TextValue):
        return {"answer": value.text}
    return {"expr": render_text(value), "latex": render_latex(value)}
