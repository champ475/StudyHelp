"""Topic-agnostic problem / step-graph domain schema.

A problem is authored as a DAG of acceptable intermediate states (`step_graph`),
not a linear list — Class 5 problems often have more than one legitimate solution
path (ARCHITECTURE.md D11). `type` is a first-class field on every step, not
inferred, so the verifier and misconception bank stay keyed consistently.

`expected_state` / student-submitted `fields` are intentionally untyped `dict`s at
this layer: this schema must stay usable by any future topic. Per-step-type typed
field models live under `verification/topics/<topic>/` next to the checkers that
know what a given step type actually means.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StepTypeEntry(BaseModel):
    """A `(topic, step_type_key)` vocabulary entry — validates seed fixtures
    for the `step_types` table before DB insert."""

    topic: str
    step_type_key: str
    description: str
    structured_input_schema: dict[str, Any]


class NcertRef(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ncert_class: int = Field(alias="class")
    chapter: int | None
    """`None` means this topic has no real counterpart chapter in the
    referenced edition (ARCHITECTURE.md D82 — `subtraction_with_borrowing`/
    `decimals`/`boxes_sketches` in the current "Maths Mela" edition). Left
    required-but-nullable rather than defaulted, so a fixture author must
    make the absence an explicit choice, not an accidental omission."""
    chapter_title: str | None
    topic: str


CheckKind = Literal[
    "numeric_value",
    "expression",
    "equation",
    "inequality",
    "tuple",
    "set",
    "short_answer",
    "choice",
    "proof_step",
    "antiderivative",
]

TRANSFORM_KINDS: frozenset[str] = frozenset({"expression", "equation", "inequality"})
"""Kinds where a line the author never wrote is still accepted when it's a
valid transform of the student's previous line (ARCHITECTURE.md D91)."""


class StepCheckSpec(BaseModel):
    """How the generic engine verifier (`verification/engine/`, D91) checks
    a node. Present only on Class 6–12 engine problems; every Class 5 node
    leaves `StepNode.check` as `None` and keeps its per-topic verifier.

    The node's `expected_state` is `{"expr": "<restricted-grammar text>"}`
    for math kinds and `{"answer": "<text>"}` for `short_answer`/`choice`."""

    kind: CheckKind
    forms: list[str] = Field(default_factory=list)
    """Form constraints the line must satisfy *in addition to* being
    equivalent (`mathexpr/forms.py`, D88) — e.g. `["solved_for:x",
    "reduced_fraction"]` on a final `x = 7/2`."""
    allow_intermediate: bool | None = None
    """Accept an unauthored line that's a valid transform of the previous
    accepted line. Defaults to True for `TRANSFORM_KINDS`, False otherwise."""
    tolerance: float | None = None
    """`numeric_value` only: absolute tolerance for rounded answers
    (e.g. 0.005 for "correct to 2 decimal places"). `None` = exact."""
    choices: list[str] | None = None
    """`choice` only: the options shown to the student (visible, not secret)."""
    domain: Literal["real", "positive", "nonnegative"] | None = None
    """Where the unknown lives, for equation/inequality solution sets
    (unset = the reals) — a length is `positive`, so `c^2 = 100` →
    `c = 10` is a valid step (D101)."""

    reasons: list[str] | None = None
    """`proof_step` only: the reasons accepted for this statement — each
    one of the problem's closed `given["reasons"]` list (D102)."""

    def accepts_intermediate(self) -> bool:
        if self.allow_intermediate is not None:
            return self.allow_intermediate
        return self.kind in TRANSFORM_KINDS


class StepNode(BaseModel):
    step_id: str
    type: str
    expected_state: dict[str, Any]
    next: list[str] = Field(default_factory=list)
    check: StepCheckSpec | None = None


class AltPath(BaseModel):
    path_id: str
    entry: str
    note: str | None = None


class Problem(BaseModel):
    problem_id: str
    ncert_ref: NcertRef
    ncert_ref_legacy: NcertRef | None = None
    """The pre-D82 "Math-Magic" edition reference this problem was
    originally authored against, kept for audit trail — `ncert_ref` itself
    now always points at the current "Maths Mela" edition (or has a `None`
    chapter/chapter_title where D82 found no real counterpart)."""
    display_label: str
    given: dict[str, Any]
    final_answer: Any
    step_graph: list[StepNode]
    alt_paths: list[AltPath] = Field(default_factory=list)

    def node(self, step_id: str) -> StepNode | None:
        return next((n for n in self.step_graph if n.step_id == step_id), None)

    def nodes_of_type(self, step_type: str) -> list[StepNode]:
        return [n for n in self.step_graph if n.type == step_type]

    def entry_step_ids(self) -> list[str]:
        """Root nodes: the canonical first step plus every named alt-path entry."""
        entries = {self.step_graph[0].step_id} if self.step_graph else set()
        entries.update(p.entry for p in self.alt_paths)
        return list(entries)

    def reachable_step_ids(self, from_step_ids: set[str]) -> set[str]:
        """Forward BFS closure over `.next` edges starting from `from_step_ids`
        (inclusive) — every node still reachable from here, not just the
        immediate next hop. A verifier that only checks the immediate
        frontier wrongly flags a valid further-along submission (e.g. a
        student who jumps straight to the final answer) as an error; this is
        what lets `verify_step()` check a submission against every node the
        DAG still permits, not just the prescribed next one."""
        seen: set[str] = set()
        frontier = set(from_step_ids)
        while frontier:
            seen.update(frontier)
            next_frontier: set[str] = set()
            for step_id in frontier:
                node = self.node(step_id)
                if node is not None:
                    next_frontier.update(n for n in node.next if n not in seen)
            frontier = next_frontier
        return seen
