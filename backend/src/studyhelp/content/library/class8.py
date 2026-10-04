"""Class 8 generators (ARCHITECTURE.md D101): squares/cubes and roots,
exponent laws, algebraic products and identities, proportional reasoning,
percentages, Pythagoras, quadrilateral angles, divisibility, area of
quadrilaterals, equations with the unknown on both sides.

Percent answers: MathLive sends `40\\%` as the number 0.4, so a percentage
answer's expected value is the fraction it denotes (2/5) and the hint asks
for the % sign."""

from __future__ import annotations

import random
from fractions import Fraction
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, fmt, generator, linear, rand, signed_term

_TRIPLES = [
    (3, 4, 5),
    (5, 12, 13),
    (6, 8, 10),
    (8, 15, 17),
    (7, 24, 25),
    (9, 12, 15),
    (12, 16, 20),
    (20, 21, 29),
]


@generator("square_root")
def square_root(rng: random.Random, params: dict[str, Any]) -> Draft:
    if params.get("cube"):
        r = rng.randint(4, 15)
        start, label = f"{r**3}^(1/3)", f"Find the cube root of {r**3}"
    else:
        r = rng.randint(11, 45)
        start, label = f"sqrt({r * r})", f"Find the square root of {r * r}"
    return Draft(
        display_label=label,
        start=start,
        nodes=[node("s1", "expression", str(r), [], ["integer"])],
        final={"expr": str(r)},
    )


@generator("perfect_square_check")
def perfect_square_check(rng: random.Random, params: dict[str, Any]) -> Draft:
    n = rng.choice([rng.randint(11, 40) ** 2, rng.randint(11, 40) ** 2 + rng.randint(1, 20)])
    answer = "yes" if int(n**0.5) ** 2 == n else "no"
    return Draft(
        display_label=f"Is {n} a perfect square?",
        start=None,
        nodes=[node("s1", "choice", answer, [], choices=["yes", "no"])],
        final={"answer": answer},
    )


@generator("exponent_law")
def exponent_law(rng: random.Random, params: dict[str, Any]) -> Draft:
    base = rng.choice(["2", "3", "5", "7", "a", "x", "m"])
    m, n = rng.randint(2, 9), rng.randint(2, 6)
    law = rng.choice(params.get("laws", ["product", "quotient", "power"]))
    if law == "product":
        start, exp = f"{base}^{m} * {base}^{n}", m + n
    elif law == "quotient":
        m = m + n
        start, exp = f"{base}^{m} / {base}^{n}", m - n
    else:
        start, exp = f"({base}^{m})^{n}", m * n
    answer = f"{base}^{exp}"
    return Draft(
        display_label=f"Write {start.replace('*', '×').replace('/', '÷')} as a single power of {base}",
        start=start,
        nodes=[node("s1", "expression", answer, [], ["single_power"])],
        final={"expr": answer},
    )


@generator("standard_form_exponent")
def standard_form_exponent(rng: random.Random, params: dict[str, Any]) -> Draft:
    mantissa = rng.choice([1.5, 2.4, 3.6, 4.5, 6.02, 7.2, 9.1])
    exponent = rng.randint(3, 9)
    value = round(mantissa * 10**exponent)
    return Draft(
        display_label=f"{value} = {mantissa} × 10ⁿ. What is n?",
        start=None,
        nodes=[node("s1", "numeric_value", str(exponent), [])],
        final={"expr": str(exponent)},
    )


@generator("expand_product")
def expand_product(rng: random.Random, params: dict[str, Any]) -> Draft:
    var = params.get("variable", "x")
    if params.get("identity") or rng.random() < 0.4:
        a = rand(rng, [-9, 9], nonzero=True)
        start = f"({linear(1, var, a)})^2"
        b2, c2 = 2 * a, a * a
        answer = f"{var}^2{signed_term(b2, var)}{signed_term(c2, '')}"
    else:
        a, b = rand(rng, [1, 5]), rand(rng, [-9, 9], nonzero=True)
        c, d = rand(rng, [1, 5]), rand(rng, [-9, 9], nonzero=True)
        start = f"({linear(a, var, b)})({linear(c, var, d)})"
        x2, x1, x0 = a * c, a * d + b * c, b * d
        lead = f"{var}^2" if x2 == 1 else f"{x2}{var}^2"
        answer = lead + (signed_term(x1, var) if x1 else "") + signed_term(x0, "")
    return Draft(
        display_label=f"Expand {start}",
        start=start,
        nodes=[node("s1", "expression", answer, [], ["expanded", "collected"])],
        final={"expr": answer},
    )


_ITEMS = [("pens", "₹"), ("notebooks", "₹"), ("kg of rice", "₹"), ("metres of cloth", "₹")]


@generator("unitary_method")
def unitary_method(rng: random.Random, params: dict[str, Any]) -> Draft:
    item, cur = rng.choice(_ITEMS)
    n, unit_price, m = rng.randint(3, 9), rng.randint(5, 60), rng.randint(2, 15)
    while m == n:
        m = rng.randint(2, 15)
    total = n * unit_price
    return Draft(
        display_label=f"{n} {item} cost {cur}{total}. How much do {m} {item} cost (in {cur})?",
        start=None,
        nodes=[
            node("s1", "expression", f"{total}/{n} * {m}", ["s2"], step_type="working"),
            node("s2", "expression", str(unit_price * m), [], ["integer"]),
        ],
        final={"expr": str(unit_price * m)},
    )


@generator("inverse_proportion")
def inverse_proportion(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        workers, days = rng.randint(2, 12), rng.randint(4, 30)
        new_workers = rng.randint(2, 15)
        if new_workers != workers and (workers * days) % new_workers == 0:
            break
    answer = workers * days // new_workers
    return Draft(
        display_label=(
            f"{workers} workers build a wall in {days} days. How many days would "
            f"{new_workers} workers take, working at the same rate?"
        ),
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"{workers} * {days} / {new_workers}",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", str(answer), [], ["integer"]),
        ],
        final={"expr": str(answer)},
    )


@generator("ratio_simplest")
def ratio_simplest(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        p, q, k = rng.randint(1, 9), rng.randint(2, 12), rng.randint(2, 9)
        if Fraction(p, q).denominator == q and p != q:
            break
    start = f"{p * k}/{q * k}"
    return Draft(
        display_label=f"Write the ratio {p * k} : {q * k} in its simplest form, as a fraction",
        start=start,
        nodes=[node("s1", "expression", f"{p}/{q}", [], ["reduced_fraction"])],
        final={"expr": f"{p}/{q}"},
    )


@generator("percentage")
def percentage(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(params.get("kinds", ["of", "as_percent", "change"]))
    if kind == "of":
        pct, base = rng.choice([5, 10, 12, 15, 20, 25, 40, 75]), rng.randint(2, 40) * 20
        value = Fraction(pct * base, 100)
        return Draft(
            display_label=f"Find {pct}% of {base}",
            start=f"{pct}/100 * {base}",
            nodes=[node("s1", "expression", fmt(value), [], ["number"])],
            final={"expr": fmt(value)},
        )
    if kind == "as_percent":
        num, den = rng.choice([(1, 4), (3, 8), (2, 5), (7, 20), (3, 4), (9, 25), (1, 8)])
        return Draft(
            display_label=f"Write {num}/{den} as a percentage (type it with the % sign)",
            start=None,
            nodes=[node("s1", "numeric_value", f"{num}/{den}", [])],
            final={"expr": f"{num}/{den}"},
        )
    old = rng.randint(4, 40) * 20
    pct = rng.choice([5, 10, 15, 20, 25])
    direction = rng.choice(["increase", "decrease"])
    new = old + old * pct // 100 if direction == "increase" else old - old * pct // 100
    return Draft(
        display_label=(
            f"A price changes from ₹{old} to ₹{new}. What is the percentage {direction}? "
            "(type it with the % sign)"
        ),
        start=None,
        nodes=[node("s1", "numeric_value", fmt(Fraction(pct, 100)), [])],
        final={"expr": fmt(Fraction(pct, 100))},
    )


@generator("pythagoras")
def pythagoras(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b, c = rng.choice(_TRIPLES)
    if rng.random() < 0.6:
        label = f"A right triangle has legs {a} cm and {b} cm. Find the hypotenuse c (in cm)."
        start = f"c^2 = {a}^2 + {b}^2"
        nodes = [
            node("s1", "equation", f"c^2 = {a * a + b * b}", ["s2"], domain="positive"),
            node("s2", "equation", f"c = {c}", [], ["solved_for:c", "integer"], domain="positive"),
        ]
        final = f"c = {c}"
    else:
        label = f"A right triangle has hypotenuse {c} cm and one leg {a} cm. Find the other leg b (in cm)."
        start = f"{a}^2 + b^2 = {c}^2"
        nodes = [
            node("s1", "equation", f"b^2 = {c * c - a * a}", ["s2"], domain="positive"),
            node("s2", "equation", f"b = {b}", [], ["solved_for:b", "integer"], domain="positive"),
        ]
        final = f"b = {b}"
    return Draft(display_label=label, start=start, nodes=nodes, final={"expr": final})


@generator("pythagorean_triple_check")
def pythagorean_triple_check(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b, c = rng.choice(_TRIPLES)
    if rng.random() < 0.5:
        c += rng.choice([-1, 1])
    answer = "yes" if a * a + b * b == c * c else "no"
    return Draft(
        display_label=f"Can {a} cm, {b} cm and {c} cm be the sides of a right triangle?",
        start=None,
        nodes=[node("s1", "choice", answer, [], choices=["yes", "no"])],
        final={"answer": answer},
    )


@generator("quadrilateral_angle")
def quadrilateral_angle(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b, c = rng.randint(60, 120), rng.randint(60, 120), rng.randint(60, 120)
    while a + b + c >= 350:
        c = rng.randint(40, 90)
    start = f"x + {a} + {b} + {c} = 360"
    return Draft(
        display_label=f"Three angles of a quadrilateral are {a}°, {b}° and {c}°. Find the fourth angle x (in degrees).",
        start=start,
        nodes=[node("s1", "equation", f"x = {360 - a - b - c}", [], ["solved_for:x"])],
        final={"expr": f"x = {360 - a - b - c}"},
    )


@generator("divisibility")
def divisibility(rng: random.Random, params: dict[str, Any]) -> Draft:
    d = rng.choice([3, 4, 6, 8, 9, 11])
    n = rng.randint(1000, 99999)
    if rng.random() < 0.5:
        n -= n % d
    answer = "yes" if n % d == 0 else "no"
    return Draft(
        display_label=f"Is {n} divisible by {d}?",
        start=None,
        nodes=[node("s1", "choice", answer, [], choices=["yes", "no"])],
        final={"answer": answer},
    )


@generator("quadrilateral_area")
def quadrilateral_area(rng: random.Random, params: dict[str, Any]) -> Draft:
    shape = rng.choice(["parallelogram", "triangle", "trapezium"])
    h = rng.randint(3, 15)
    if shape == "parallelogram":
        base = rng.randint(4, 20)
        working, value, desc = (
            f"{base} * {h}",
            Fraction(base * h),
            f"base {base} cm and height {h} cm",
        )
    elif shape == "triangle":
        base = rng.randint(4, 20)
        working, value, desc = (
            f"1/2 * {base} * {h}",
            Fraction(base * h, 2),
            f"base {base} cm and height {h} cm",
        )
    else:
        p, q = rng.randint(4, 15), rng.randint(4, 15)
        working = f"1/2 * ({p} + {q}) * {h}"
        value, desc = (
            Fraction((p + q) * h, 2),
            f"parallel sides {p} cm and {q} cm and height {h} cm",
        )
    return Draft(
        display_label=f"Find the area of a {shape} with {desc} (in sq cm).",
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", fmt(value), [], ["number"]),
        ],
        final={"expr": fmt(value)},
    )


@generator("linear_equation_both_sides")
def linear_equation_both_sides(rng: random.Random, params: dict[str, Any]) -> Draft:
    var = params.get("variable", "x")
    while True:
        a, c = rand(rng, [2, 9]), rand(rng, [1, 8])
        if abs(a - c) >= 2:  # k = ±1 would make both milestones the same line
            break
    solution = rand(rng, [-8, 12], nonzero=True)
    b = rand(rng, [-15, 15], nonzero=True)
    d = (a - c) * solution + b
    start = f"{linear(a, var, b)} = {linear(c, var, d)}"
    k = a - c
    return Draft(
        display_label=f"Solve {start}",
        start=start,
        nodes=[
            node("s1", "equation", f"{linear(k, var, 0)} = {d - b}", ["s2"]),
            node("s2", "equation", f"{var} = {solution}", [], [f"solved_for:{var}"]),
        ],
        final={"expr": f"{var} = {solution}"},
    )


@generator("range_of_data")
def range_of_data(rng: random.Random, params: dict[str, Any]) -> Draft:
    data = rng.sample(range(5, 99), rng.randint(6, 9))
    start = f"{max(data)} - {min(data)}"
    return Draft(
        display_label=f"Find the range of: {', '.join(map(str, data))}",
        start=None,
        nodes=[
            node("s1", "expression", start, ["s2"], step_type="working"),
            node("s2", "expression", str(max(data) - min(data)), [], ["integer"]),
        ],
        final={"expr": str(max(data) - min(data))},
    )


@generator("euler_formula")
def euler_formula(rng: random.Random, params: dict[str, Any]) -> Draft:
    solids = {
        "cube": (6, 8, 12),
        "cuboid": (6, 8, 12),
        "triangular prism": (5, 6, 9),
        "square pyramid": (5, 5, 8),
        "tetrahedron": (4, 4, 6),
        "pentagonal prism": (7, 10, 15),
    }
    name, (f, v, e) = rng.choice(list(solids.items()))
    ask = rng.choice(["faces", "vertices", "edges"])
    if ask == "edges":
        start, answer = f"{f} + {v} - x = 2", e
        known = f"{f} faces and {v} vertices"
    elif ask == "faces":
        start, answer = f"x + {v} - {e} = 2", f
        known = f"{v} vertices and {e} edges"
    else:
        start, answer = f"{f} + x - {e} = 2", v
        known = f"{f} faces and {e} edges"
    return Draft(
        display_label=f"A {name} has {known}. Use F + V − E = 2 to find the number of {ask}, x.",
        start=start,
        nodes=[node("s1", "equation", f"x = {answer}", [], ["solved_for:x"])],
        final={"expr": f"x = {answer}"},
    )
