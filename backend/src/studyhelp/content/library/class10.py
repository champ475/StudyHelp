"""Class 10 generators (ARCHITECTURE.md D104): HCF/LCM, zeros of
quadratics, pairs of linear equations, quadratic equations, AP terms,
similar-triangle ratios, section formula and midpoints, trigonometric
ratios and standard angles, heights and distances, tangents, sectors and
arcs, combined solids, grouped-data mean and mode, two-dice probability.

Systems are given as a `start` system so every line is checked as a
consequence of it; roots are answered as a list (`x = 2, x = 3`) or a set
(D104)."""

from __future__ import annotations

import random
from fractions import Fraction
from math import gcd
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, fmt, generator, linear, rand, signed_term


def _p(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


def _lcm(a: int, b: int) -> int:
    return a * b // gcd(a, b)


@generator("hcf_lcm_product")
def hcf_lcm_product(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        g = rng.choice([2, 3, 4, 6, 7, 9, 12, 15])
        a, b = g * rng.randint(2, 12), g * rng.randint(2, 12)
        if a != b and gcd(a, b) == g:
            break
    lcm = _lcm(a, b)
    return Draft(
        display_label=f"The HCF of {a} and {b} is {g}. Use HCF × LCM = product of the numbers to find their LCM.",
        start=None,
        nodes=[
            node("s1", "expression", f"{a}*{b}/{g}", ["s2"], step_type="working"),
            node("s2", "expression", str(lcm), [], ["integer"]),
        ],
        final={"expr": str(lcm)},
    )


@generator("zeros_of_quadratic")
def zeros_of_quadratic(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        p, q = rand(rng, [-8, 8], nonzero=True), rand(rng, [-8, 8], nonzero=True)
        if p != q and p + q != 0:
            break
    poly = f"x^2{signed_term(-(p + q), 'x')}{signed_term(p * q, '')}"
    return Draft(
        display_label=f"Find the zeros of p(x) = {poly}. (Write x = …, x = …)",
        start=f"{poly} = 0",
        nodes=[
            node(
                "s1",
                "equation",
                f"({linear(1, 'x', -p)})({linear(1, 'x', -q)}) = 0",
                ["s2"],
                ["factored"],
            ),
            node("s2", "set", f"{{{p}, {q}}}", [], allow_intermediate=True),
        ],
        final={"expr": f"{{{p}, {q}}}"},
    )


@generator("sum_product_of_zeros")
def sum_product_of_zeros(rng: random.Random, params: dict[str, Any]) -> Draft:
    a = rng.choice([1, 2, 3, 4, 5])
    b, c = rand(rng, [-12, 12], nonzero=True), rand(rng, [-12, 12], nonzero=True)
    poly = f"{linear(a, 'x^2', 0) if a != 1 else 'x^2'}{signed_term(b, 'x')}{signed_term(c, '')}"
    if rng.random() < 0.5:
        label, value = f"Without solving, find the sum of the zeros of {poly}.", Fraction(-b, a)
    else:
        label, value = f"Without solving, find the product of the zeros of {poly}.", Fraction(c, a)
    return Draft(
        display_label=label,
        start=None,
        nodes=[node("s1", "numeric_value", fmt(value), [])],
        final={"expr": fmt(value)},
    )


@generator("linear_pair_system")
def linear_pair_system(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        x, y = rand(rng, [-6, 8]), rand(rng, [-6, 8])
        a1, b1 = rand(rng, [-5, 5], nonzero=True), rand(rng, [-5, 5], nonzero=True)
        a2, b2 = rand(rng, [-5, 5], nonzero=True), rand(rng, [-5, 5], nonzero=True)
        if a1 * b2 != a2 * b1:
            break
    c1, c2 = a1 * x + b1 * y, a2 * x + b2 * y
    eq1 = f"{linear(a1, 'x', 0)}{signed_term(b1, 'y')} = {c1}"
    eq2 = f"{linear(a2, 'x', 0)}{signed_term(b2, 'y')} = {c2}"
    return Draft(
        display_label=f"Solve the pair of equations: {eq1} and {eq2}. Finish with (x, y).",
        start=f"{eq1}, {eq2}",
        nodes=[
            # `y = …` first is fine too: any line the system implies is a
            # valid intermediate (D104).
            node("s1", "equation", f"x = {x}", ["s2"], ["solved_for:x"]),
            node("s2", "tuple", f"({x}, {y})", []),
        ],
        final={"expr": f"({x}, {y})"},
    )


@generator("quadratic_by_factorisation")
def quadratic_by_factorisation(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        a = rng.choice([1, 1, 2, 3])
        p, q = rand(rng, [-7, 7], nonzero=True), rand(rng, [-7, 7], nonzero=True)
        if p != q:
            break
    # a(x - p)(x - q) = 0
    b, c = -a * (p + q), a * p * q
    lead = "x^2" if a == 1 else f"{a}x^2"
    equation = f"{lead}{signed_term(b, 'x') if b else ''}{signed_term(c, '')} = 0"
    factored = (
        f"({linear(1, 'x', -p)})({linear(1, 'x', -q)}) = 0"
        if a == 1
        else f"{a}({linear(1, 'x', -p)})({linear(1, 'x', -q)}) = 0"
    )
    return Draft(
        display_label=f"Solve {equation} by factorisation. (Write x = …, x = …)",
        start=equation,
        nodes=[
            node("s1", "equation", factored, ["s2"], ["factored"]),
            node("s2", "set", f"{{{p}, {q}}}", [], allow_intermediate=True),
        ],
        final={"expr": f"{{{p}, {q}}}"},
    )


@generator("quadratic_discriminant")
def quadratic_discriminant(rng: random.Random, params: dict[str, Any]) -> Draft:
    a = rng.choice([1, 2, 3])
    kind = rng.choice(["two", "equal", "none"])
    if kind == "equal":
        r = rand(rng, [-5, 5], nonzero=True)
        b, c = -2 * a * r, a * r * r
    elif kind == "two":
        p, q = rand(rng, [-6, 6]), rand(rng, [-6, 6])
        while p == q:
            q = rand(rng, [-6, 6])
        b, c = -a * (p + q), a * p * q
    else:
        b = rand(rng, [-4, 4])
        c = (b * b) // (4 * a) + rng.randint(1, 6)
    d = b * b - 4 * a * c
    answer = {
        "two": "two distinct real roots",
        "equal": "two equal real roots",
        "none": "no real roots",
    }[kind]
    lead = "x^2" if a == 1 else f"{a}x^2"
    equation = f"{lead}{signed_term(b, 'x') if b else ''}{signed_term(c, '') if c else ''} = 0"
    return Draft(
        display_label=f"Find the discriminant of {equation} and say what its roots are.",
        start=None,
        nodes=[
            node("s1", "numeric_value", str(d), ["s2"], step_type="working"),
            node(
                "s2",
                "choice",
                answer,
                [],
                choices=["two distinct real roots", "two equal real roots", "no real roots"],
            ),
        ],
        final={"answer": answer},
    )


@generator("ap_which_term")
def ap_which_term(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, d, n = rand(rng, [-10, 20]), rand(rng, [2, 9]), rng.randint(10, 60)
    value = a + (n - 1) * d
    terms = ", ".join(str(a + i * d) for i in range(3))
    return Draft(
        display_label=f"Which term of the AP {terms}, … is {value}?",
        start=f"{a} + (n - 1)*{d} = {value}",
        nodes=[
            node("s1", "equation", f"(n - 1)*{d} = {value - a}", ["s2"], domain="positive"),
            node("s2", "equation", f"n = {n}", [], ["solved_for:n", "integer"], domain="positive"),
        ],
        final={"expr": f"n = {n}"},
    )


@generator("bpt_ratio")
def bpt_ratio(rng: random.Random, params: dict[str, Any]) -> Draft:
    ad, db, k = rng.randint(2, 9), rng.randint(2, 9), rng.randint(1, 4)
    ae = ad * k
    ec = Fraction(ae * db, ad)
    while ec.denominator != 1:
        ad, db, k = rng.randint(2, 9), rng.randint(2, 9), rng.randint(1, 4)
        ae = ad * k
        ec = Fraction(ae * db, ad)
    return Draft(
        display_label=(
            f"In △ABC, DE ∥ BC with D on AB and E on AC. AD = {ad} cm, DB = {db} cm and "
            f"AE = {ae} cm. Find x = EC (in cm)."
        ),
        start=f"{ad}/{db} = {ae}/x",
        nodes=[
            node("s1", "equation", f"{ad}x = {ae * db}", ["s2"], domain="positive"),
            node("s2", "equation", f"x = {fmt(ec)}", [], ["solved_for:x"], domain="positive"),
        ],
        final={"expr": f"x = {fmt(ec)}"},
    )


@generator("section_point")
def section_point(rng: random.Random, params: dict[str, Any]) -> Draft:
    midpoint = params.get("midpoint") or rng.random() < 0.4
    m, n = (1, 1) if midpoint else (rng.randint(1, 4), rng.randint(1, 4))
    while True:
        x1, y1 = rand(rng, [-8, 8]), rand(rng, [-8, 8])
        x2, y2 = rand(rng, [-8, 8]), rand(rng, [-8, 8])
        px, py = Fraction(m * x2 + n * x1, m + n), Fraction(m * y2 + n * y1, m + n)
        if (x1, y1) != (x2, y2) and px.denominator == 1 and py.denominator == 1:
            break
    if midpoint:
        label = f"Find the midpoint of the segment joining A({x1}, {y1}) and B({x2}, {y2})."
    else:
        label = f"Find the point that divides the segment joining A({x1}, {y1}) and B({x2}, {y2}) internally in the ratio {m} : {n}."
    answer = f"({fmt(px)}, {fmt(py)})"
    return Draft(
        display_label=label,
        start=None,
        nodes=[node("s1", "tuple", answer, [])],
        final={"expr": answer},
    )


_RATIOS = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29)]


@generator("trig_ratio_from_one")
def trig_ratio_from_one(rng: random.Random, params: dict[str, Any]) -> Draft:
    opp, adj, hyp = rng.choice(_RATIOS)
    if rng.random() < 0.5:
        opp, adj = adj, opp
    given, want = rng.choice(
        [("sin", "cos"), ("sin", "tan"), ("cos", "sin"), ("tan", "cos"), ("cos", "tan")]
    )
    ratio = {"sin": Fraction(opp, hyp), "cos": Fraction(adj, hyp), "tan": Fraction(opp, adj)}
    g = ratio[given]
    answer = fmt(ratio[want])
    return Draft(
        display_label=f"A is an acute angle and {given} A = {g.numerator}/{g.denominator}. Find {want} A.",
        start=None,
        nodes=[node("s1", "numeric_value", answer, [])],
        final={"expr": answer},
    )


_STANDARD = [
    ("sin(60°)*cos(30°) + sin(30°)*cos(60°)", "1"),
    ("2*tan(45°) + cos(30°) - sin(60°)", "2"),
    ("sin(30°)^2 + cos(30°)^2", "1"),
    ("cos(45°)*cos(45°) - sin(45°)*sin(45°)", "0"),
    ("tan(60°)^2 - 1", "2"),
    ("2*sin(30°)*cos(30°)", "sqrt(3)/2"),
    ("(sin(30°) + cos(60°))/tan(45°)", "1"),
    ("cos(60°)/sin(30°)", "1"),
    ("4*sin(30°)^2 + 3*tan(30°)^2", "2"),
    ("sec(60°) - tan(45°)", "1"),
]


@generator("trig_standard_angles")
def trig_standard_angles(rng: random.Random, params: dict[str, Any]) -> Draft:
    expression, value = _STANDARD[int(params.get("_index", 0)) % len(_STANDARD)]
    forms = ["number"] if "sqrt" not in value else ["simplest_exact"]
    return Draft(
        display_label=f"Evaluate {expression.replace('*', ' ')}",
        start=expression,
        nodes=[node("s1", "expression", value, [], forms)],
        final={"expr": value},
    )


@generator("height_distance")
def height_distance(rng: random.Random, params: dict[str, Any]) -> Draft:
    angle = rng.choice([30, 45, 60])
    d = rng.choice([10, 12, 15, 20, 24, 30, 40, 50])
    exact = {30: f"{d}/3 sqrt(3)", 45: str(d), 60: f"{d}sqrt(3)"}[angle]
    if angle == 30 and d % 3 == 0:
        exact = f"{d // 3}sqrt(3)"
    return Draft(
        display_label=(
            f"From a point {d} m from the foot of a tower on level ground, the angle of elevation "
            f"of its top is {angle}°. Find the height h of the tower (in m)."
        ),
        start=f"tan({angle}°) = h/{d}",
        nodes=[
            node("s1", "equation", f"h = {d}*tan({angle}°)", ["s2"], domain="positive"),
            node(
                "s2",
                "equation",
                f"h = {exact}",
                [],
                ["solved_for:h", "simplest_exact"],
                domain="positive",
            ),
        ],
        final={"expr": f"h = {exact}"},
    )


@generator("tangent_length")
def tangent_length(rng: random.Random, params: dict[str, Any]) -> Draft:
    r, t, op = rng.choice([(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (6, 8, 10)])
    return Draft(
        display_label=(
            f"A tangent PQ touches a circle of radius {r} cm at P. The distance from the centre O to Q "
            f"is {op} cm. Find x = PQ, the length of the tangent (in cm)."
        ),
        start=f"x^2 + {r}^2 = {op}^2",
        nodes=[
            node("s1", "equation", f"x^2 = {op * op - r * r}", ["s2"], domain="positive"),
            node("s2", "equation", f"x = {t}", [], ["solved_for:x", "integer"], domain="positive"),
        ],
        final={"expr": f"x = {t}"},
    )


@generator("sector_measure")
def sector_measure(rng: random.Random, params: dict[str, Any]) -> Draft:
    theta = rng.choice([30, 40, 45, 60, 72, 90, 120, 135, 150])
    r = rng.choice([3, 4, 6, 7, 8, 9, 10, 12, 14])
    if rng.random() < 0.5:
        label = f"Find the area of a sector of angle {theta}° in a circle of radius {r} cm, in terms of π (sq cm)."
        working, value = f"{theta}/360*pi*{r}^2", Fraction(theta * r * r, 360)
    else:
        label = f"Find the length of the arc of a sector of angle {theta}° in a circle of radius {r} cm, in terms of π (cm)."
        working, value = f"{theta}/360*2*pi*{r}", Fraction(theta * 2 * r, 360)
    answer = (
        f"{value.numerator}pi"
        if value.denominator == 1
        else f"{value.numerator}/{value.denominator} pi"
    )
    if value.numerator == 1:
        answer = "pi" if value.denominator == 1 else f"pi/{value.denominator}"
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", answer, [], ["simplest_exact"]),
        ],
        final={"expr": answer},
    )


@generator("combined_solid")
def combined_solid(rng: random.Random, params: dict[str, Any]) -> Draft:
    r = 3 * rng.randint(1, 3)
    h = rng.randint(4, 15)
    kind = rng.choice(["cylinder_hemisphere", "cone_hemisphere", "cylinder_two_hemispheres"])
    if kind == "cylinder_hemisphere":
        label = f"A solid is a cylinder of radius {r} cm and height {h} cm with a hemisphere of the same radius on top. Find its volume, in terms of π (cubic cm)."
        working, value = f"pi*{r}^2*{h} + 2/3*pi*{r}^3", Fraction(r * r * h) + Fraction(2 * r**3, 3)
    elif kind == "cone_hemisphere":
        label = f"A toy is a cone of radius {r} cm and height {h} cm on a hemisphere of the same radius. Find its volume, in terms of π (cubic cm)."
        working, value = (
            f"1/3*pi*{r}^2*{h} + 2/3*pi*{r}^3",
            Fraction(r * r * h, 3) + Fraction(2 * r**3, 3),
        )
    else:
        label = f"A capsule is a cylinder of radius {r} cm and length {h} cm with a hemisphere at each end. Find its volume, in terms of π (cubic cm)."
        working, value = f"pi*{r}^2*{h} + 4/3*pi*{r}^3", Fraction(r * r * h) + Fraction(4 * r**3, 3)
    answer = (
        f"{value.numerator}pi"
        if value.denominator == 1
        else f"{value.numerator}/{value.denominator} pi"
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


@generator("grouped_mean")
def grouped_mean(rng: random.Random, params: dict[str, Any]) -> Draft:
    width = rng.choice([10, 20])
    start = rng.choice([0, 10, 20])
    while True:
        freqs = [rng.randint(2, 12) for _ in range(5)]
        mids = [start + width * i + width // 2 for i in range(5)]
        total_fx, total_f = sum(f * x for f, x in zip(freqs, mids, strict=True)), sum(freqs)
        if total_fx % total_f == 0 or (2 * total_fx) % total_f == 0:
            break
    mean = Fraction(total_fx, total_f)
    classes = ", ".join(
        f"{start + width * i}–{start + width * (i + 1)}: {f}" for i, f in enumerate(freqs)
    )
    return Draft(
        display_label=f"Find the mean of this grouped data (class: frequency) — {classes}.",
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"{total_fx}/{total_f}",
                ["s2"],
                ["fraction"],
                step_type="working",
            ),
            node(
                "s2",
                "expression",
                fmt(mean) if mean.denominator == 1 else str(float(mean)),
                [],
                ["integer"] if mean.denominator == 1 else ["decimal"],
            ),
        ],
        final={"expr": fmt(mean) if mean.denominator == 1 else str(float(mean))},
    )


@generator("grouped_mode")
def grouped_mode(rng: random.Random, params: dict[str, Any]) -> Draft:
    width = rng.choice([10, 20])
    while True:
        f0, f1, f2 = rng.randint(2, 10), rng.randint(11, 20), rng.randint(2, 10)
        low = rng.choice([10, 20, 30, 40])
        mode = low + Fraction(f1 - f0, 2 * f1 - f0 - f2) * width
        if mode.denominator in (1, 2, 4, 5):
            break
    value = fmt(mode) if mode.denominator == 1 else str(float(mode))
    return Draft(
        display_label=(
            f"The modal class is {low}–{low + width} with frequency {f1}; the classes before and after it "
            f"have frequencies {f0} and {f2}. Find the mode using l + (f1 − f0)/(2f1 − f0 − f2) × h."
        ),
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"{low} + ({f1} - {f0})/(2*{f1} - {f0} - {f2})*{width}",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", value, [], ["number"]),
        ],
        final={"expr": value},
    )


@generator("two_dice_probability")
def two_dice_probability(rng: random.Random, params: dict[str, Any]) -> Draft:
    target = rng.randint(2, 12)
    favourable = 6 - abs(7 - target)
    p = Fraction(favourable, 36)
    nodes = (
        [node("s1", "expression", fmt(p), [], ["reduced_fraction"])]
        if p.denominator == 36
        else [
            node("s1", "expression", f"{favourable}/36", ["s2"], ["fraction"], step_type="working"),
            node("s2", "expression", fmt(p), [], ["reduced_fraction"]),
        ]
    )
    return Draft(
        display_label=f"Two dice are thrown together. What is the probability that the sum is {target}?",
        start=None,
        nodes=nodes,
        final={"expr": fmt(p)},
    )


@generator("quadratic_formula")
def quadratic_formula(rng: random.Random, params: dict[str, Any]) -> Draft:
    """Irrational roots via the quadratic formula; the student can write
    them with ± in one line (D108)."""
    while True:
        a = rng.choice([1, 1, 2, 3])
        b, c = rand(rng, [-9, 9], nonzero=True), rand(rng, [-9, 9], nonzero=True)
        d = b * b - 4 * a * c
        root = int(d**0.5) if d > 0 else 0
        if d > 0 and root * root != d:
            break
    lead = "x^2" if a == 1 else f"{a}x^2"
    equation = f"{lead}{signed_term(b, 'x')}{signed_term(c, '')} = 0"
    roots = f"{{({-b} + sqrt({d}))/{2 * a}, ({-b} - sqrt({d}))/{2 * a}}}"
    return Draft(
        display_label=(
            f"Solve {equation} using the quadratic formula. "
            "(You can write both roots at once with ±.)"
        ),
        start=None,
        nodes=[
            node("s1", "numeric_value", str(d), ["s2"], step_type="working"),
            node("s2", "set", roots, []),
        ],
        final={"expr": roots},
    )
