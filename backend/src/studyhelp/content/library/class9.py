"""Class 9 generators (ARCHITECTURE.md D103): coordinates and distance,
linear polynomials, surds, algebraic identities and factorisation, circle
measures and angles, Heron's formula, probability, sequences and
progressions, combined averages, Euclid's algorithm, parallelogram angles,
lines in two variables, surface area and volume.

Exact irrational answers (`49π`, `2√5`) use the `simplest_exact` form;
NCERT Class 9 leaves π symbolic unless told otherwise."""

from __future__ import annotations

import random
from fractions import Fraction
from math import gcd, isqrt
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, fmt, generator, linear, rand, signed_term

_TRIPLES = [(3, 4, 5), (6, 8, 10), (5, 12, 13), (8, 15, 17), (9, 12, 15), (12, 16, 20)]


def _p(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


def _surd(n: int) -> str:
    """√n in simplest form, as authoring text: `2sqrt(5)`, `sqrt(7)`, `6`."""
    k = 1
    for f in range(isqrt(n), 1, -1):
        if n % (f * f) == 0:
            k = f
            break
    rest = n // (k * k)
    if rest == 1:
        return str(k)
    return f"sqrt({rest})" if k == 1 else f"{k}sqrt({rest})"


@generator("distance_between_points")
def distance_between_points(rng: random.Random, params: dict[str, Any]) -> Draft:
    x1, y1 = rand(rng, [-6, 6]), rand(rng, [-6, 6])
    if params.get("surd"):
        while True:
            dx, dy = rand(rng, [1, 6]), rand(rng, [1, 6])
            if isqrt(dx * dx + dy * dy) ** 2 != dx * dx + dy * dy:
                break
        answer, forms = _surd(dx * dx + dy * dy), ["simplest_exact"]
    else:
        dx, dy, d = rng.choice(_TRIPLES)
        answer, forms = str(d), ["integer"]
    dx, dy = dx * rng.choice([-1, 1]), dy * rng.choice([-1, 1])
    x2, y2 = x1 + dx, y1 + dy
    working = f"sqrt(({x2} - {_p(x1)})^2 + ({y2} - {_p(y1)})^2)"
    return Draft(
        display_label=f"Find the distance between A({x1}, {y1}) and B({x2}, {y2}).",
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", answer, [], forms),
        ],
        final={"expr": answer},
    )


@generator("quadrant")
def quadrant(rng: random.Random, params: dict[str, Any]) -> Draft:
    x, y = rand(rng, [-9, 9], nonzero=True), rand(rng, [-9, 9], nonzero=True)
    answer = {(True, True): "I", (False, True): "II", (False, False): "III", (True, False): "IV"}[
        (x > 0, y > 0)
    ]
    return Draft(
        display_label=f"In which quadrant does the point ({x}, {y}) lie?",
        start=None,
        nodes=[node("s1", "choice", answer, [], choices=["I", "II", "III", "IV"])],
        final={"answer": answer},
    )


@generator("linear_pattern_rule")
def linear_pattern_rule(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, d = rand(rng, [-5, 12]), rand(rng, [2, 9])
    terms = ", ".join(str(a + i * d) for i in range(4))
    rule = linear(d, "n", a - d)
    return Draft(
        display_label=f"A pattern goes {terms}, … Write the rule for its nth term (use n).",
        start=None,
        nodes=[
            node("s1", "expression", f"{a} + (n - 1)*{d}", ["s2"], step_type="working"),
            node("s2", "expression", rule, [], ["expanded", "collected"]),
        ],
        final={"expr": rule},
    )


@generator("evaluate_linear_polynomial")
def evaluate_linear_polynomial(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rand(rng, [-9, 9], nonzero=True), rand(rng, [-12, 12], nonzero=True)
    k = rand(rng, [-6, 8], nonzero=True)
    return Draft(
        display_label=f"p(x) = {linear(a, 'x', b)}. Find p({k}).",
        start=None,
        nodes=[
            node("s1", "expression", f"{a}*{_p(k)} + {_p(b)}", ["s2"], step_type="working"),
            node("s2", "expression", str(a * k + b), [], ["integer"]),
        ],
        final={"expr": str(a * k + b)},
    )


@generator("zero_of_linear")
def zero_of_linear(rng: random.Random, params: dict[str, Any]) -> Draft:
    a = rand(rng, [2, 9])
    b = rand(rng, [-15, 15], nonzero=True)
    zero = Fraction(-b, a)
    forms = ["solved_for:x"] + (["reduced_fraction"] if zero.denominator > 1 else [])
    start = f"{linear(a, 'x', b)} = 0"
    return Draft(
        display_label=f"Find the zero of p(x) = {linear(a, 'x', b)} (solve p(x) = 0).",
        start=start,
        nodes=[
            node("s1", "equation", f"{a}x = {-b}", ["s2"]),
            node("s2", "equation", f"x = {fmt(zero)}", [], forms),
        ],
        final={"expr": f"x = {fmt(zero)}"},
    )


@generator("simplify_surd")
def simplify_surd(rng: random.Random, params: dict[str, Any]) -> Draft:
    k, m = rng.randint(2, 9), rng.choice([2, 3, 5, 6, 7, 10, 11])
    n = k * k * m
    return Draft(
        display_label=f"Write √{n} in its simplest form.",
        start=f"sqrt({n})",
        nodes=[node("s1", "expression", f"{k}sqrt({m})", [], ["simplest_exact"])],
        final={"expr": f"{k}sqrt({m})"},
    )


@generator("factorise_quadratic")
def factorise_quadratic(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        p, q = rand(rng, [-9, 9], nonzero=True), rand(rng, [-9, 9], nonzero=True)
        if p + q != 0:
            break
    start = f"x^2{signed_term(p + q, 'x')}{signed_term(p * q, '')}"
    answer = f"({linear(1, 'x', p)})({linear(1, 'x', q)})"
    return Draft(
        display_label=f"Factorise {start}",
        start=start,
        nodes=[node("s1", "expression", answer, [], ["factored"])],
        final={"expr": answer},
    )


@generator("expand_cube")
def expand_cube(rng: random.Random, params: dict[str, Any]) -> Draft:
    a = rand(rng, [-5, 5], nonzero=True)
    start = f"({linear(1, 'x', a)})^3"
    answer = f"x^3{signed_term(3 * a, 'x^2')}{signed_term(3 * a * a, 'x')}{signed_term(a**3, '')}"
    return Draft(
        display_label=f"Expand {start}",
        start=start,
        nodes=[node("s1", "expression", answer, [], ["expanded", "collected"])],
        final={"expr": answer},
    )


@generator("circle_half_chord")
def circle_half_chord(rng: random.Random, params: dict[str, Any]) -> Draft:
    d, x, r = rng.choice(_TRIPLES)
    if rng.random() < 0.5:
        d, x = x, d
    return Draft(
        display_label=(
            f"A circle has radius {r} cm. A chord AB is {d} cm from the centre O, and M is the "
            "foot of the perpendicular from O. Find x = AM (in cm)."
        ),
        start=f"x^2 + {d}^2 = {r}^2",
        nodes=[
            node("s1", "equation", f"x^2 = {r * r - d * d}", ["s2"], domain="positive"),
            node("s2", "equation", f"x = {x}", [], ["solved_for:x", "integer"], domain="positive"),
        ],
        final={"expr": f"x = {x}"},
    )


@generator("circle_angle")
def circle_angle(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(params.get("kinds", ["centre", "cyclic", "semicircle", "same_segment"]))
    if kind == "centre":
        a = rng.randint(20, 85)
        label = f"An arc subtends ∠ACB = {a}° at a point C on the circle. Find x = ∠AOB at the centre O (in degrees)."
        start, answer = None, 2 * a
    elif kind == "cyclic":
        a = rng.randint(50, 130)
        label = f"ABCD is a cyclic quadrilateral with ∠A = {a}°. Find x = ∠C (in degrees)."
        start, answer = f"x + {a} = 180", 180 - a
    elif kind == "semicircle":
        a = rng.randint(20, 70)
        label = f"AB is a diameter and C is on the circle, with ∠CAB = {a}°. Find x = ∠CBA (in degrees)."
        start, answer = f"x + {a} + 90 = 180", 90 - a
    else:
        a = rng.randint(25, 80)
        label = f"Points C and D are on the same side of chord AB, with ∠ACB = {a}°. Find x = ∠ADB (in degrees)."
        start, answer = None, a  # same-segment angles: nothing to work out
    return Draft(
        display_label=label,
        start=start,
        nodes=[node("s1", "equation", f"x = {answer}", [], ["solved_for:x", "integer"])],
        final={"expr": f"x = {answer}"},
    )


_HERONIAN = [
    (13, 14, 15),
    (5, 12, 13),
    (9, 10, 17),
    (10, 13, 13),
    (6, 8, 10),
    (7, 15, 20),
    (13, 20, 21),
    (11, 13, 20),
]


@generator("heron_area")
def heron_area(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b, c = rng.choice(_HERONIAN)
    k = rng.choice([1, 1, 2])
    a, b, c = a * k, b * k, c * k
    s = (a + b + c) // 2
    area = isqrt(s * (s - a) * (s - b) * (s - c))
    return Draft(
        display_label=f"Find the area of a triangle with sides {a} cm, {b} cm and {c} cm using Heron's formula (in sq cm).",
        start=None,
        nodes=[
            node("s1", "expression", str(s), ["s2"], ["integer"], step_type="working"),
            node(
                "s2",
                "expression",
                f"sqrt({s}*({s} - {a})*({s} - {b})*({s} - {c}))",
                ["s3"],
                step_type="working",
            ),
            node("s3", "expression", str(area), [], ["integer"]),
        ],
        final={"expr": str(area)},
    )


@generator("circle_measure")
def circle_measure(rng: random.Random, params: dict[str, Any]) -> Draft:
    r = rng.randint(2, 15)
    if rng.random() < 0.5:
        label = f"Find the area of a circle of radius {r} cm, in terms of π (sq cm)."
        working, answer = f"pi*{r}^2", f"{r * r}pi"
    else:
        label = f"Find the circumference of a circle of radius {r} cm, in terms of π (cm)."
        working, answer = f"2*pi*{r}", f"{2 * r}pi"
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", answer, [], ["simplest_exact"]),
        ],
        final={"expr": answer},
    )


@generator("probability_simple")
def probability_simple(rng: random.Random, params: dict[str, Any]) -> Draft:
    scenario = rng.choice(["die", "coins", "bag", "cards"])
    if scenario == "die":
        event, favourable = rng.choice(
            [
                ("an even number", 3),
                ("a number greater than 4", 2),
                ("a prime number", 3),
                ("a 6", 1),
                ("a multiple of 3", 2),
            ]
        )
        label, total = f"A fair die is rolled. What is the probability of getting {event}?", 6
    elif scenario == "coins":
        event, favourable = rng.choice(
            [("exactly one head", 2), ("two heads", 1), ("at least one head", 3)]
        )
        label, total = f"Two fair coins are tossed. What is the probability of getting {event}?", 4
    elif scenario == "bag":
        red, blue, green = rng.randint(2, 9), rng.randint(2, 9), rng.randint(1, 6)
        favourable, total = red, red + blue + green
        label = (
            f"A bag has {red} red, {blue} blue and {green} green balls. One ball is drawn at "
            "random. What is the probability that it is red?"
        )
    else:
        event, favourable = rng.choice(
            [("a king", 4), ("a heart", 13), ("a red card", 26), ("an ace of spades", 1)]
        )
        label, total = (
            f"A card is drawn from a well-shuffled deck of 52. What is the probability of getting {event}?",
            52,
        )
    p = Fraction(favourable, total)
    if p.denominator == total:  # already in lowest terms: one step
        nodes = [node("s1", "expression", fmt(p), [], ["reduced_fraction"])]
    else:
        nodes = [
            node(
                "s1",
                "expression",
                f"{favourable}/{total}",
                ["s2"],
                ["fraction"],
                step_type="working",
            ),
            node("s2", "expression", fmt(p), [], ["reduced_fraction"]),
        ]
    return Draft(display_label=label, start=None, nodes=nodes, final={"expr": fmt(p)})


@generator("progression_term")
def progression_term(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(params.get("kinds", ["ap_term", "ap_sum", "gp_term"]))
    if kind == "ap_term":
        a, d, n = rand(rng, [-10, 20]), rand(rng, [-6, 9], nonzero=True), rng.randint(8, 40)
        terms = ", ".join(str(a + i * d) for i in range(3))
        label = f"Find the {n}th term of the AP {terms}, …"
        working, value = f"{a} + ({n} - 1)*{_p(d)}", a + (n - 1) * d
    elif kind == "ap_sum":
        a, d, n = rand(rng, [1, 15]), rand(rng, [1, 7]), rng.choice([10, 12, 15, 20, 25])
        terms = ", ".join(str(a + i * d) for i in range(3))
        label = f"Find the sum of the first {n} terms of the AP {terms}, …"
        working, value = f"{n}/2*(2*{a} + ({n} - 1)*{d})", n * (2 * a + (n - 1) * d) // 2
    else:
        a, r, n = rng.randint(1, 5), rng.choice([2, 3, -2]), rng.randint(4, 7)
        terms = ", ".join(str(a * r**i) for i in range(3))
        label = f"Find the {n}th term of the GP {terms}, …"
        working, value = f"{a}*{_p(r)}^({n} - 1)", a * r ** (n - 1)
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", str(value), [], ["integer"]),
        ],
        final={"expr": str(value)},
    )


@generator("combined_mean")
def combined_mean(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        n1, n2 = rng.randint(10, 40), rng.randint(10, 40)
        m1, m2 = rng.randint(30, 90), rng.randint(30, 90)
        total = n1 * m1 + n2 * m2
        if m1 != m2 and total % (n1 + n2) == 0:
            break
    mean = total // (n1 + n2)
    return Draft(
        display_label=(
            f"Section A has {n1} students with an average mark of {m1}; section B has {n2} "
            f"students averaging {m2}. Find the average mark of all {n1 + n2} students."
        ),
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"({n1}*{m1} + {n2}*{m2})/({n1} + {n2})",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", str(mean), [], ["integer"]),
        ],
        final={"expr": str(mean)},
    )


@generator("euclid_hcf")
def euclid_hcf(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        g = rng.randint(6, 60)
        a, b = g * rng.randint(5, 40), g * rng.randint(5, 40)
        if a != b and gcd(a, b) == g:
            break
    return Draft(
        display_label=f"Use Euclid's algorithm to find the HCF of {max(a, b)} and {min(a, b)}.",
        start=None,
        nodes=[node("s1", "numeric_value", str(g), [])],
        final={"expr": str(g)},
    )


@generator("parallelogram_angle")
def parallelogram_angle(rng: random.Random, params: dict[str, Any]) -> Draft:
    a = rng.randint(40, 140)
    while a == 90:
        a = rng.randint(40, 140)
    opposite = rng.random() < 0.4
    if opposite:
        label = f"In parallelogram ABCD, ∠A = {a}°. Find x = ∠C (in degrees)."
        start, answer = None, a
    else:
        label = f"In parallelogram ABCD, ∠A = {a}°. Find x = ∠B (in degrees)."
        start, answer = f"x + {a} = 180", 180 - a
    return Draft(
        display_label=label,
        start=start,
        nodes=[node("s1", "equation", f"x = {answer}", [], ["solved_for:x", "integer"])],
        final={"expr": f"x = {answer}"},
    )


@generator("slope_two_points")
def slope_two_points(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        x1, y1, x2, y2 = (rand(rng, [-8, 8]) for _ in range(4))
        if x1 != x2 and y1 != y2:
            break
    slope = Fraction(y2 - y1, x2 - x1)
    return Draft(
        display_label=f"Find the slope of the line through P({x1}, {y1}) and Q({x2}, {y2}).",
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"({y2} - {_p(y1)})/({x2} - {_p(x1)})",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", fmt(slope), [], ["reduced_fraction"]),
        ],
        final={"expr": fmt(slope)},
    )


@generator("slope_intercept_form")
def slope_intercept_form(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        a, b = rand(rng, [-6, 6], nonzero=True), rand(rng, [2, 6])
        c = rand(rng, [-18, 18], nonzero=True)
        if a % b != 0 or c % b != 0:
            break
    m, k = Fraction(-a, b), Fraction(c, b)
    start = f"{linear(a, 'x', 0)} + {b}y = {c}"
    answer = f"y = {fmt(m)}x" + (f" + {fmt(k)}" if k > 0 else f" - {fmt(-k)}" if k < 0 else "")
    return Draft(
        display_label=f"Write {start} in the form y = mx + c.",
        start=start,
        nodes=[
            node("s1", "equation", f"{b}y = {c}{signed_term(-a, 'x')}", ["s2"]),
            node("s2", "equation", answer, [], ["solved_for:y"]),
        ],
        final={"expr": answer},
    )


@generator("point_on_line")
def point_on_line(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rand(rng, [1, 5]), rand(rng, [1, 5])
    x = rand(rng, [-5, 5])
    y = rand(rng, [-5, 5])
    c = a * x + b * y + (0 if rng.random() < 0.5 else rng.choice([-1, 1]))
    answer = "yes" if a * x + b * y == c else "no"
    return Draft(
        display_label=f"Does the point ({x}, {y}) lie on the line {linear(a, 'x', 0)} + {linear(b, 'y', 0)} = {c}?",
        start=None,
        nodes=[node("s1", "choice", answer, [], choices=["yes", "no"])],
        final={"answer": answer},
    )


@generator("solid_measure")
def solid_measure(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(params.get("kinds", ["cylinder", "cone", "sphere", "hemisphere", "cuboid"]))
    r, h = rng.randint(2, 12), rng.randint(3, 20)
    if kind == "cylinder":
        label = f"Find the volume of a cylinder with radius {r} cm and height {h} cm, in terms of π (cubic cm)."
        working, value = f"pi*{r}^2*{h}", Fraction(r * r * h)
    elif kind == "cone":
        h = 3 * rng.randint(1, 7)
        label = f"Find the volume of a cone with radius {r} cm and height {h} cm, in terms of π (cubic cm)."
        working, value = f"1/3*pi*{r}^2*{h}", Fraction(r * r * h, 3)
    elif kind == "sphere":
        r = 3 * rng.randint(1, 4)
        label = f"Find the volume of a sphere of radius {r} cm, in terms of π (cubic cm)."
        working, value = f"4/3*pi*{r}^3", Fraction(4 * r**3, 3)
    elif kind == "hemisphere":
        label = (
            f"Find the curved surface area of a hemisphere of radius {r} cm, in terms of π (sq cm)."
        )
        working, value = f"2*pi*{r}^2", Fraction(2 * r * r)
    else:
        length, b = rng.randint(3, 15), rng.randint(3, 15)
        label = f"Find the total surface area of a cuboid {length} cm × {b} cm × {h} cm (sq cm)."
        area = 2 * (length * b + b * h + h * length)
        return Draft(
            display_label=label,
            start=None,
            nodes=[
                node(
                    "s1",
                    "expression",
                    f"2*({length}*{b} + {b}*{h} + {h}*{length})",
                    ["s2"],
                    step_type="working",
                ),
                node("s2", "expression", str(area), [], ["integer"]),
            ],
            final={"expr": str(area)},
        )
    answer = (
        f"{fmt(value)}pi" if value.denominator == 1 else f"{value.numerator}/{value.denominator} pi"
    )
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", answer, [], ["simplest_exact"]),
        ],
        final={"expr": answer},
    )
