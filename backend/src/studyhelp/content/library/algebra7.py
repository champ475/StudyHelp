"""Class 7 algebra, angle-pair, triangle and data generators (ARCHITECTURE.md
D99). Angle unknowns stay in plain numbers (D99 geometry convention)."""

from __future__ import annotations

import random
from fractions import Fraction
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, fmt, generator, linear, rand, signed_term

_PAIRS = {
    "vertically opposite": ("=", "Vertically opposite angles are equal."),
    "linear pair": ("+180", "Angles in a linear pair add up to 180°."),
    "corresponding": ("=", "Corresponding angles on parallel lines are equal."),
    "alternate interior": ("=", "Alternate interior angles on parallel lines are equal."),
    "co-interior": ("+180", "Co-interior angles on parallel lines add up to 180°."),
}


@generator("angle_pair")
def angle_pair(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(params.get("pairs", list(_PAIRS)))
    rule, _ = _PAIRS[kind]
    known = rng.randint(25, 155)
    lines = (
        "two intersecting lines"
        if kind in ("vertically opposite", "linear pair")
        else "a transversal crossing two parallel lines"
    )
    if rule == "=":
        answer = known
        nodes = [node("s1", "equation", f"x = {known}", [], ["solved_for:x"])]
        start_value = None
    else:
        start_value = f"x + {known} = 180"
        answer = 180 - known
        nodes = [node("s1", "equation", f"x = {answer}", [], ["solved_for:x"])]
    return Draft(
        display_label=f"For {lines}, x and {known}° are {kind} angles. Find x (in degrees).",
        start=start_value,
        nodes=nodes,
        final={"expr": f"x = {answer}"},
    )


@generator("triangle_third_angle")
def triangle_third_angle(rng: random.Random, params: dict[str, Any]) -> Draft:
    a = rng.randint(20, 100)
    b = rng.randint(20, 160 - a)
    start = f"x + {a} + {b} = 180"
    return Draft(
        display_label=f"Two angles of a triangle are {a}° and {b}°. Find the third angle x (in degrees).",
        start=start,
        nodes=[
            node("s1", "equation", f"x = 180 - {a + b}", ["s2"]),
            node("s2", "equation", f"x = {180 - a - b}", [], ["solved_for:x", "integer"]),
        ],
        final={"expr": f"x = {180 - a - b}"},
    )


@generator("triangle_inequality")
def triangle_inequality(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rng.randint(3, 12), rng.randint(3, 12)
    c = rng.choice(
        [a + b + rng.randint(0, 3), abs(a - b) + rng.randint(1, max(1, a + b - abs(a - b) - 1))]
    )
    answer = "yes" if abs(a - b) < c < a + b else "no"
    return Draft(
        display_label=f"Can {a} cm, {b} cm and {c} cm be the sides of a triangle?",
        start=None,
        nodes=[node("s1", "choice", answer, [], choices=["yes", "no"])],
        final={"answer": answer},
    )


@generator("substitute_value")
def substitute_value(rng: random.Random, params: dict[str, Any]) -> Draft:
    var = params.get("variable", "x")
    a, b = rand(rng, [2, 9]), rand(rng, [-12, 12], nonzero=True)
    value = rand(rng, [-6, 9], nonzero=True)
    expr = linear(a, var, b)
    shown_value = f"({value})" if value < 0 else str(value)
    start = f"{a}*{shown_value}" + signed_term(b, "")
    result = a * value + b
    return Draft(
        display_label=f"Find the value of {expr} when {var} = {value}",
        start=start,
        nodes=[node("s1", "expression", str(result), [], ["number"])],
        final={"expr": str(result)},
    )


@generator("linear_equation_one_step")
def linear_equation_one_step(rng: random.Random, params: dict[str, Any]) -> Draft:
    var = params.get("variable", "x")
    kind = rng.choice(["add", "multiply"])
    solution = rand(rng, [-10, 15], nonzero=True)
    if kind == "add":
        b = rand(rng, [-15, 15], nonzero=True)
        start = f"{var}{signed_term(b, '')} = {solution + b}"
    else:
        a = rand(rng, [2, 9])
        start = f"{a}{var} = {a * solution}"
    return Draft(
        display_label=f"Solve {start}",
        start=start,
        nodes=[node("s1", "equation", f"{var} = {solution}", [], [f"solved_for:{var}"])],
        final={"expr": f"{var} = {solution}"},
    )


@generator("mean_of_data")
def mean_of_data(rng: random.Random, params: dict[str, Any]) -> Draft:
    n = rng.randint(4, 7)
    while True:
        data = [rng.randint(5, 60) for _ in range(n)]
        if sum(data) % n == 0 or params.get("allow_fraction"):
            break
    mean = Fraction(sum(data), n)
    total = " + ".join(map(str, data))
    return Draft(
        display_label=f"Find the mean of: {', '.join(map(str, data))}",
        start=f"({total}) / {n}",
        nodes=[
            node(
                "s1", "expression", f"{sum(data)} / {n}", ["s2"], ["fraction"], step_type="working"
            ),
            node("s2", "expression", fmt(mean), [], ["reduced_fraction"]),
        ],
        final={"expr": fmt(mean)},
    )


@generator("median_of_data")
def median_of_data(rng: random.Random, params: dict[str, Any]) -> Draft:
    n = rng.choice([5, 7, 9])
    data = rng.sample(range(10, 99), n)
    median = sorted(data)[n // 2]
    return Draft(
        display_label=f"Find the median of: {', '.join(map(str, data))}",
        start=None,
        nodes=[
            node(
                "s1",
                "tuple",
                "(" + ", ".join(map(str, sorted(data))) + ")",
                ["s2"],
                step_type="working",
            ),
            node("s2", "numeric_value", str(median), []),
        ],
        final={"expr": str(median)},
    )
