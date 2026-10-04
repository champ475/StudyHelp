"""Malrule specs (fixtures) and the matcher (ARCHITECTURE.md D92).

A spec names a transform from `transforms.py`, the topics it applies to
(`"*"` = every engine topic — for cross-grade algebra malrules like sign
errors), which check kinds, the misconception it evidences, and a
citation. Fixtures live in `seed/fixtures/malrules/*.json`; they are
configuration, not data rows — like D24's executable buggy rules, they
never touch the database.

Matching is deterministic: for each applicable spec, generate the wrong
line(s) its transform predicts from the student's previous line, and
compare with the student's actual line by *mathematical equivalence*
(solution sets for relations), so a student who made the malrule's
mistake and then also simplified still matches. A candidate that is
itself correct (equivalent to the milestone) is never a match.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

from studyhelp.classification.malrules.transforms import TRANSFORMS, MalruleContext
from studyhelp.mathexpr.equivalence import Verdict, exprs_equivalent, relations_equivalent
from studyhelp.mathexpr.values import ExprValue, MathValue, RelationValue

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "seed" / "fixtures" / "malrules"


class MalruleSpec(BaseModel):
    id: str
    bug_code: str
    transform: str
    topics: list[str] = Field(default_factory=lambda: ["*"])
    applies_to_kinds: list[str]
    misconception_id: str | None = None
    """Bank entry this malrule evidences, when one exists for the topic;
    shared (`"*"`) malrules usually have none and carry their own
    `typical_mindset` instead."""
    typical_mindset: str
    citation: str


@dataclass(frozen=True)
class EngineErrorContext:
    """What the malrule matcher needs about one wrong engine line: the
    milestone's check kind, the line the student was transforming, the
    correct milestone, and what they actually wrote."""

    kind: str
    base: MathValue | None
    correct: MathValue
    student: MathValue
    proof_error: str | None = None
    """Structured proofs only (D102): the verifier's own deterministic
    diagnosis — `wrong_reason`, `premise_missing` or `correspondence`."""


@dataclass(frozen=True)
class MalruleMatch:
    spec: MalruleSpec
    candidate: MathValue


def load_malrules(directory: Path = FIXTURE_DIR) -> list[MalruleSpec]:
    specs: list[MalruleSpec] = []
    for path in sorted(directory.glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            spec = MalruleSpec.model_validate(row)
            if spec.transform not in TRANSFORMS:
                raise ValueError(f"{path.name}/{spec.id}: unknown transform '{spec.transform}'")
            specs.append(spec)
    ids = [s.id for s in specs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate malrule ids")
    return specs


@lru_cache(maxsize=1)
def _all_specs() -> tuple[MalruleSpec, ...]:
    return tuple(load_malrules())


def _equivalent(a: MathValue, b: MathValue) -> Verdict:
    if isinstance(a, RelationValue) and isinstance(b, RelationValue):
        return relations_equivalent(a, b).verdict
    if isinstance(a, ExprValue) and isinstance(b, ExprValue):
        return exprs_equivalent(a.expr, b.expr).verdict
    return Verdict.NOT_EQUIVALENT


def match_malrule(
    *,
    topic: str,
    kind: str,
    base: MathValue | None,
    correct: MathValue,
    student: MathValue,
    specs: tuple[MalruleSpec, ...] | None = None,
) -> MalruleMatch | None:
    """Topic-specific specs are tried before shared ones, each in fixture
    order; first match wins."""
    pool = specs if specs is not None else _all_specs()
    ordered = [s for s in pool if topic in s.topics] + [s for s in pool if "*" in s.topics]
    context = MalruleContext(base=base, correct=correct)
    for spec in ordered:
        if kind not in spec.applies_to_kinds:
            continue
        try:
            candidates = TRANSFORMS[spec.transform](context)
        except (TypeError, ValueError, ArithmeticError, AttributeError):
            continue
        for candidate in candidates:
            if _equivalent(candidate, correct) is Verdict.EQUIVALENT:
                continue  # the "malrule" happens to be right here — not evidence
            if _equivalent(candidate, student) is Verdict.EQUIVALENT:
                return MalruleMatch(spec=spec, candidate=candidate)
    return None
