"""Verifier pipeline boundary types.

`verify_step()` is a hard pipeline gate called directly by application code —
never a tool the LLM decides when to invoke (ARCHITECTURE.md D1). Everything
here is deterministic, structured data; no free text.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from studyhelp.schemas.step_schema import Problem


class StudentStep(BaseModel):
    """A structured step submission.

    `fields` arrives as an unambiguous structured JSON value from the
    math-aware input widget (ARCHITECTURE.md D12) — never a raw string to
    parse. Per-step-type typed field models live next to each topic's
    checkers, which parse `fields` into them at point of use.
    """

    step_type: str
    fields: dict[str, Any]


class ProblemState(BaseModel):
    problem: Problem
    accepted_step_ids: list[str] = Field(default_factory=list)
    previous_line: dict[str, Any] | None = None
    """Engine problems only (ARCHITECTURE.md D91): the `StudentStep.fields`
    of the student's last *accepted* line, so an unauthored line can be
    checked as a valid transform of it. `None` on the first line (the
    problem's `given["start"]` is the base then) and for Class 5 topics,
    which never read it."""


class FieldDiscrepancy(BaseModel):
    field: str
    expected: Any
    actual: Any


class ErrorSignal(BaseModel):
    """Descriptive, not diagnostic.

    Reports which fields differ from which candidate step; says nothing about
    *why* the student got it wrong. Misconception classification is a
    downstream, LLM-touching concern (Phase 2) — the verifier stays dumb and
    deterministic (ARCHITECTURE.md D1).
    """

    kind: Literal["field_mismatch", "wrong_step_type", "malformed", "none"]
    discrepant_fields: list[FieldDiscrepancy] = Field(default_factory=list)
    nearest_matched_step_id: str | None = None
    note: str | None = None
    """e.g. "non_adjacent_valid_match", "low_confidence_passthrough"."""


class VerifyResult(BaseModel):
    is_valid: bool
    matched_step_id: str | None
    confidence: float
    """Confidence in the verdict issued (`is_valid`), on the same meaning for
    every topic (ARCHITECTURE.md D86): 1.0 for a deterministic exact match
    or an unambiguous grammar-parsed reject, `NON_ADJACENT_MATCH_CONFIDENCE`
    for a skip-ahead match, and the field-agreement ratio where the verdict
    itself is threshold-gated on it (subtraction's `REJECT_THRESHOLD`
    reject/passthrough, D2/D22). This is the verifier's *raw* signal — the
    calibrated probability logged per turn comes from
    `calibration/scoring.py::score_verify`."""
    field_agreement: float | None = None
    """Fraction of the nearest reachable node's fields the submission got
    right, on every `field_mismatch` result. Previously folded into
    `confidence` as `1 - agreement` for six topics and as `agreement` for
    subtraction — two opposite meanings under one name (D86)."""
    error_signal: ErrorSignal | None = None
    parsed_fields: dict[str, Any] | None = None
    """Populated only by topics whose `StudentStep.fields` isn't already the
    structured shape downstream consumers need (e.g. fractions' free-text
    `{"text": ...}` — ARCHITECTURE.md's free-text-input supersede entry).
    Structured-widget topics leave this `None`; callers fall back to
    `StudentStep.fields` in that case, which is already structured."""
