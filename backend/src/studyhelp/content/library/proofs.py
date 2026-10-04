"""`proof_bank`: authored structured two-column proofs (ARCHITECTURE.md
D102). Each item is a theorem or exercise from the chapter — given facts,
the closed reason list, the figure, and the proof as a dependency graph:
every step names the statements it rests on (`after`). Items live in the
class spec as reviewable data and are taken in order (deterministic).

Proof reasons need subject-expert review like every misconception entry
(D5) — the closed list is what keeps the verifier deterministic, so a
missing alternative reason is a content bug to fix here, never something
the LLM is allowed to accept."""

from __future__ import annotations

import random
from typing import Any

from studyhelp.content.builders import proof_step
from studyhelp.content.generators import Draft, generator


@generator("proof_bank")
def proof_bank(rng: random.Random, params: dict[str, Any]) -> Draft:
    items: list[dict[str, Any]] = params["items"]
    item = items[int(params.get("_index", 0)) % len(items)]
    reasons: list[str] = list(item.get("reasons") or params["reasons"])
    steps: list[dict[str, Any]] = item["steps"]
    dependents: dict[str, list[str]] = {step["id"]: [] for step in steps}
    for step in steps:
        for premise in step.get("after", []):
            dependents[premise].append(step["id"])
    nodes = [
        proof_step(step["id"], step["statement"], list(step["reasons"]), dependents[step["id"]])
        for step in steps
    ]
    given: dict[str, Any] = {"facts": list(item.get("facts", [])), "reasons": reasons}
    if "figure" in item:
        given["diagram_spec"] = {"type": "figure", **item["figure"]}
    return Draft(
        display_label=item["q"],
        start=None,
        nodes=nodes,
        final={"expr": steps[-1]["statement"]},
        given=given,
    )
