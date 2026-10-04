"""`question_bank`: authored question/answer items for answer-check
chapters (constructions, properties, logic) — the items live in the class
spec, reviewable as data, and become ordinary single-step problems
(ARCHITECTURE.md D99). Items are taken in order (deterministic)."""

from __future__ import annotations

import random
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, generator


@generator("question_bank")
def question_bank(rng: random.Random, params: dict[str, Any]) -> Draft:
    items: list[dict[str, Any]] = params["items"]
    item = items[int(params.get("_index", 0)) % len(items)]
    kind = item.get("kind", "choice" if "choices" in item else "short_answer")
    if kind == "numeric_value":
        nodes = [node("s1", "numeric_value", str(item["a"]), [])]
        final: dict[str, Any] = {"expr": str(item["a"])}
    elif kind == "choice":
        nodes = [node("s1", "choice", str(item["a"]), [], choices=list(item["choices"]))]
        final = {"answer": str(item["a"])}
    else:
        nodes = [node("s1", "short_answer", str(item["a"]), [])]
        final = {"answer": str(item["a"])}
    return Draft(
        display_label=item["q"],
        start=None,
        nodes=nodes,
        final=final,
        given=item.get("given"),
    )
