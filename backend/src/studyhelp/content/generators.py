"""Parametric problem generators (ARCHITECTURE.md D95) — the main scaling
lever for Classes 6–12 content (plan flaw 20: Class 5's 140 hand-written
JSON problems took the whole first build; ~110 more chapters can't be
authored that way).

A *generator* is reviewable Python (registered by name) that turns a
seeded RNG plus a template's parameters into one problem's step graph via
`content/builders.py`. A *template* (`seed/fixtures/content_templates/
class<NN>/*.json`) names a generator, its parameters, a count and a seed.
`scripts/generate_problems.py` expands templates into ordinary problem
fixture files, which are then committed and reviewed like hand-written
ones — generation is an authoring aid, never a runtime step, and every
generated problem must pass `validate_engine_problem()` (CAS-checked)
before it's written.

Determinism: same template + same seed → byte-identical fixtures, so a
re-run produces a clean (empty) diff and any change is reviewable.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from studyhelp.content.builders import node, problem
from studyhelp.schemas.step_schema import NcertRef, Problem
from studyhelp.verification.engine.validation import validate_engine_problem


@dataclass(frozen=True)
class Draft:
    """What a generator returns: everything except identity/curriculum,
    which the template supplies."""

    display_label: str
    start: str | None
    nodes: list[dict[str, Any]]
    final: dict[str, Any]
    given: dict[str, Any] | None = None


Generator = Callable[[random.Random, dict[str, Any]], Draft]
GENERATORS: dict[str, Generator] = {}


def generator(name: str) -> Callable[[Generator], Generator]:
    def register(func: Generator) -> Generator:
        GENERATORS[name] = func
        return func

    return register


class Template(BaseModel):
    template_id: str
    generator: str
    count: int = Field(ge=1, le=200)
    seed: int
    ncert_ref: NcertRef
    params: dict[str, Any] = Field(default_factory=dict)


def fmt(value: Fraction) -> str:
    return (
        str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"
    )


def signed_term(coefficient: int, text: str) -> str:
    sign = "-" if coefficient < 0 else "+"
    magnitude = abs(coefficient)
    body = text if magnitude == 1 and text else f"{magnitude}{text}"
    return f" {sign} {body}"


def linear(a: int, var: str, b: int) -> str:
    head = var if a == 1 else f"-{var}" if a == -1 else f"{a}{var}"
    return head + (signed_term(b, "") if b else "")


def rand(rng: random.Random, bounds: list[int], *, nonzero: bool = False) -> int:
    lo, hi = bounds
    while True:
        value = rng.randint(lo, hi)
        if not (nonzero and value == 0):
            return value


@generator("linear_equation_two_step")
def _linear_equation_two_step(rng: random.Random, params: dict[str, Any]) -> Draft:
    """`ax + b = c` → `ax = c − b` → `x = v`. With `fraction_solutions`,
    `v` may be a reduced fraction (and the final form requires it)."""
    var = params.get("variable", "x")
    a = rand(rng, params.get("coefficient", [2, 9]), nonzero=True)
    while a in (1, -1):  # x = ... would make both milestones the same line
        a = rand(rng, params.get("coefficient", [2, 9]), nonzero=True)
    b = rand(rng, params.get("constant", [-15, 15]), nonzero=True)
    if params.get("fraction_solutions"):
        rhs = rand(rng, params.get("rhs", [-30, 30]))
        solution = Fraction(rhs - b, a)
    else:
        solution = Fraction(rand(rng, params.get("solution", [-10, 12])))
    c = int(a * solution + b) if solution.denominator == 1 else int(rhs)
    start = f"{linear(a, var, b)} = {c}"
    forms = [f"solved_for:{var}"] + (["reduced_fraction"] if solution.denominator > 1 else [])
    return Draft(
        display_label=f"Solve {start}",
        start=start,
        nodes=[
            node("s1_isolate_term", "equation", f"{linear(a, var, 0)} = {c - b}", ["s2_solve"]),
            node("s2_solve", "equation", f"{var} = {fmt(solution)}", [], forms),
        ],
        final={"expr": f"{var} = {fmt(solution)}"},
    )


@generator("simplify_linear_expression")
def _simplify_linear_expression(rng: random.Random, params: dict[str, Any]) -> Draft:
    """`k(x + m) + n·x + p` → expand → collect. Two milestones: the
    expanded form (form `expanded`) and the collected answer (form
    `collected`)."""
    var = params.get("variable", "x")
    k = rand(rng, params.get("multiplier", [2, 6]), nonzero=True)
    m = rand(rng, params.get("inner_constant", [-9, 9]), nonzero=True)
    n = rand(rng, params.get("extra_coefficient", [-5, 5]), nonzero=True)
    while k + n == 0:  # keep a variable term in the answer
        n = rand(rng, params.get("extra_coefficient", [-5, 5]), nonzero=True)
    p = rand(rng, params.get("extra_constant", [-9, 9]))
    tail = signed_term(n, var) + (signed_term(p, "") if p else "")
    start = f"{k}({linear(1, var, m)})" + tail
    expanded = f"{k}{var}" + signed_term(k * m, "") + tail
    a, b = k + n, k * m + p
    collected = linear(a, var, b)
    return Draft(
        display_label=f"Simplify {start}",
        start=start,
        nodes=[
            node("s1_expand", "expression", expanded, ["s2_collect"], ["expanded"]),
            node("s2_collect", "expression", collected, [], ["collected", "expanded"]),
        ],
        final={"expr": collected},
    )


def expand_template(template: Template) -> list[Problem]:
    import studyhelp.content.library  # noqa: F401  (registers the domain generators)

    try:
        make = GENERATORS[template.generator]
    except KeyError:
        raise ValueError(
            f"{template.template_id}: unknown generator {template.generator}"
        ) from None
    rng = random.Random(template.seed)
    problems: list[Problem] = []
    seen_labels: set[str] = set()
    attempts = 0
    while len(problems) < template.count:
        attempts += 1
        if attempts > template.count * 50:
            raise ValueError(f"{template.template_id}: couldn't generate enough distinct problems")
        # `_index` lets bank-style generators walk their items in order.
        draft = make(rng, {**template.params, "_index": len(problems)})
        if draft.display_label in seen_labels:
            continue
        seen_labels.add(draft.display_label)
        given = dict(draft.given or {})
        candidate = problem(
            f"{template.template_id}-{len(problems) + 1:03d}",
            draft.nodes,
            draft.final,
            start=draft.start,
            student_class=template.ncert_ref.ncert_class,
            topic=template.ncert_ref.topic,
            chapter=template.ncert_ref.chapter,
            chapter_title=template.ncert_ref.chapter_title,
            display_label=draft.display_label,
            given=given,
        )
        validate_engine_problem(candidate)
        problems.append(candidate)
    return problems


def load_templates(directory: Path) -> list[Template]:
    return [
        Template.model_validate(json.loads(path.read_text(encoding="utf-8")))
        for path in sorted(directory.rglob("*.json"))
    ]
