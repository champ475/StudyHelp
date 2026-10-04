"""Data-handling generators (ARCHITECTURE.md D99): questions read off a
bar chart the frontend draws from `given.diagram_spec` (D96)."""

from __future__ import annotations

import random
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, generator

_CONTEXTS = [
    ("Books read by students", ["Asha", "Ravi", "Meena", "Kabir", "Tara"]),
    ("Mangoes sold", ["Mon", "Tue", "Wed", "Thu", "Fri"]),
    ("Votes for favourite sport", ["Cricket", "Football", "Kabaddi", "Hockey"]),
    ("Trees planted by classes", ["6A", "6B", "6C", "6D"]),
]


@generator("bar_chart_question")
def bar_chart_question(rng: random.Random, params: dict[str, Any]) -> Draft:
    title, labels = rng.choice(_CONTEXTS)
    values = [rng.randint(2, 30) for _ in labels]
    while len(set(values)) < len(values):
        values = [rng.randint(2, 30) for _ in labels]
    kind = rng.choice(params.get("questions", ["total", "difference", "most"]))
    spec = {
        "type": "bar_chart",
        "bars": [{"label": lab, "value": v} for lab, v in zip(labels, values, strict=True)],
        "y_label": title,
    }
    if kind == "most":
        answer = labels[values.index(max(values))]
        return Draft(
            display_label=f"{title}: which has the most?",
            start=None,
            nodes=[node("s1", "choice", answer, [], choices=list(labels))],
            final={"answer": answer},
            given={"diagram_spec": spec, "table": dict(zip(labels, values, strict=True))},
        )
    if kind == "difference":
        i, j = rng.sample(range(len(labels)), 2)
        if values[i] < values[j]:
            i, j = j, i
        start = f"{values[i]} - {values[j]}"
        answer = str(values[i] - values[j])
        label = f"{title}: how many more for {labels[i]} than {labels[j]}?"
    else:
        start = " + ".join(map(str, values))
        answer = str(sum(values))
        label = f"{title}: what is the total?"
    return Draft(
        display_label=label,
        start=start,
        nodes=[node("s1", "expression", answer, [], ["number"])],
        final={"expr": answer},
        given={"diagram_spec": spec, "table": dict(zip(labels, values, strict=True))},
    )
