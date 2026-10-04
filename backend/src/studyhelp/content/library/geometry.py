"""Geometry and mensuration generators (ARCHITECTURE.md D99). Angle
unknowns are written in plain numbers ("in degrees" in the question) so a
student who omits the ° sign isn't marked wrong for units."""

from __future__ import annotations

import random
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, generator


def angle_type(degrees: int) -> str:
    if degrees < 90:
        return "acute"
    if degrees == 90:
        return "right"
    if degrees < 180:
        return "obtuse"
    if degrees == 180:
        return "straight"
    return "reflex"


@generator("angle_classify")
def angle_classify(rng: random.Random, params: dict[str, Any]) -> Draft:
    degrees = rng.choice(
        [rng.randint(10, 85), 90, rng.randint(95, 175), 180, rng.randint(190, 350)]
    )
    answer = angle_type(degrees)
    return Draft(
        display_label=f"What type of angle measures {degrees}°?",
        start=None,
        nodes=[
            node(
                "s1",
                "choice",
                answer,
                [],
                choices=["acute", "right", "obtuse", "straight", "reflex"],
            )
        ],
        final={"answer": answer},
    )


_TOTALS = {
    90: "together make a right angle",
    180: "lie on a straight line",
    360: "are the angles around a point",
}


@generator("angle_unknown")
def angle_unknown(rng: random.Random, params: dict[str, Any]) -> Draft:
    total = rng.choice(params.get("totals", [90, 180, 360]))
    known = rng.randint(10, total - 10)
    var = params.get("variable", "x")
    start = f"{var} + {known} = {total}"
    return Draft(
        display_label=f"Two angles {_TOTALS[total]}. One is {known}°. Find the other, {var} (in degrees).",
        start=start,
        nodes=[node("s1", "equation", f"{var} = {total - known}", [], [f"solved_for:{var}"])],
        final={"expr": f"{var} = {total - known}"},
    )


@generator("rectangle_measure")
def rectangle_measure(rng: random.Random, params: dict[str, Any]) -> Draft:
    """Perimeter or area of a rectangle/square: write the formula with the
    numbers, then the value."""
    measure = rng.choice(params.get("measures", ["perimeter", "area"]))
    square = rng.random() < 0.3
    length = rng.randint(3, 25)
    width = length if square else rng.randint(2, length - 1)
    shape = "square" if square else "rectangle"
    if measure == "perimeter":
        working = f"4*{length}" if square else f"2({length} + {width})"
        value = 4 * length if square else 2 * (length + width)
        unit = "cm"
    else:
        working = f"{length}^2" if square else f"{length}*{width}"
        value = length * width
        unit = "sq cm"
    sides = f"side {length} cm" if square else f"length {length} cm and width {width} cm"
    return Draft(
        display_label=f"Find the {measure} of a {shape} with {sides} (in {unit}).",
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", str(value), [], ["number"]),
        ],
        final={"expr": str(value)},
        given={
            "diagram_spec": {
                "type": "polygon",
                "vertices": [
                    {"x": 0, "y": 0, "label": "A"},
                    {"x": length, "y": 0, "label": "B"},
                    {"x": length, "y": width, "label": "C"},
                    {"x": 0, "y": width, "label": "D"},
                ],
                "side_labels": [f"{length} cm", f"{width} cm", None, None],
            }
        },
    )


@generator("polygon_symmetry")
def polygon_symmetry(rng: random.Random, params: dict[str, Any]) -> Draft:
    names = {
        3: "equilateral triangle",
        4: "square",
        5: "regular pentagon",
        6: "regular hexagon",
        8: "regular octagon",
    }
    n = rng.choice(list(names))
    asked = rng.choice(["lines of symmetry", "order of rotational symmetry"])
    return Draft(
        display_label=f"How many {asked} does a {names[n]} have?"
        if asked == "lines of symmetry"
        else f"What is the {asked} of a {names[n]}?",
        start=None,
        nodes=[node("s1", "numeric_value", str(n), [])],
        final={"expr": str(n)},
    )
