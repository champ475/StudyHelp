"""Class 11 generators (ARCHITECTURE.md D105): set operations, Cartesian
products, radian measure and trigonometric values, complex numbers,
linear inequalities, permutations and combinations, binomial
coefficients, GP sums, straight lines, circles and parabolas, 3D distance,
limits and derivatives, variance, probability of combined events.

Calculus and combinatorics are answered by their *result* (the student
types the derivative, the count) — notation like d/dx, lim and ⁿCᵣ is
read by the editor but never needs to be parsed (TODO #4)."""

from __future__ import annotations

import random
from fractions import Fraction
from math import comb, factorial, gcd, isqrt, perm
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, fmt, generator, linear, rand, signed_term


def _p(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


def _surd(n: int) -> str:
    k = 1
    for f in range(isqrt(n), 1, -1):
        if n % (f * f) == 0:
            k = f
            break
    rest = n // (k * k)
    if rest == 1:
        return str(k)
    return f"sqrt({rest})" if k == 1 else f"{k}sqrt({rest})"


def _set(items: set[int]) -> str:
    return "{" + ", ".join(str(i) for i in sorted(items)) + "}"


@generator("set_operation")
def set_operation(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        a = set(rng.sample(range(1, 13), rng.randint(3, 6)))
        b = set(rng.sample(range(1, 13), rng.randint(3, 6)))
        op = rng.choice(["∪", "∩", "−"])
        result = a | b if op == "∪" else a & b if op == "∩" else a - b
        if result:
            break
    return Draft(
        display_label=f"A = {_set(a)}, B = {_set(b)}. Find A {op} B.",
        start=None,
        nodes=[node("s1", "set", _set(result), [])],
        final={"expr": _set(result)},
    )


@generator("count_subsets_products")
def count_subsets_products(rng: random.Random, params: dict[str, Any]) -> Draft:
    if rng.random() < 0.5:
        n = rng.randint(2, 7)
        label, working, value = (
            f"How many subsets does a set with {n} elements have?",
            f"2^{n}",
            2**n,
        )
    else:
        m, n = rng.randint(2, 8), rng.randint(2, 8)
        label = f"n(A) = {m} and n(B) = {n}. How many elements does A × B have?"
        working, value = f"{m}*{n}", m * n
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", str(value), [], ["integer"]),
        ],
        final={"expr": str(value)},
    )


@generator("function_value")
def function_value(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b, c = rand(rng, [-4, 4], nonzero=True), rand(rng, [-9, 9]), rand(rng, [-9, 9])
    k = rand(rng, [-5, 5])
    lead = "x^2" if a == 1 else "-x^2" if a == -1 else f"{a}x^2"
    f = lead + (signed_term(b, "x") if b else "") + (signed_term(c, "") if c else "")
    value = a * k * k + b * k + c
    return Draft(
        display_label=f"f(x) = {f}. Find f({k}).",
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"{a}*{_p(k)}^2 + {b}*{_p(k)} + {_p(c)}",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", str(value), [], ["integer"]),
        ],
        final={"expr": str(value)},
    )


@generator("degrees_to_radians")
def degrees_to_radians(rng: random.Random, params: dict[str, Any]) -> Draft:
    degrees = rng.choice(
        [15, 18, 20, 36, 40, 45, 72, 75, 100, 105, 120, 135, 150, 210, 240, 270, 300, 315, 330]
    )
    value = Fraction(degrees, 180)
    answer = (
        "pi"
        if value == 1
        else f"{value.numerator}pi"
        if value.denominator == 1
        else f"pi/{value.denominator}"
        if value.numerator == 1
        else f"{value.numerator}pi/{value.denominator}"
    )
    return Draft(
        display_label=f"Convert {degrees}° into radians (in terms of π).",
        start=None,
        nodes=[
            # Not `{degrees}*pi/180`: that tree *is* the degree measure `{degrees}°`.
            node("s1", "expression", f"{degrees}/180*pi", ["s2"], step_type="working"),
            node("s2", "expression", answer, [], ["simplest_exact"]),
        ],
        final={"expr": answer},
    )


_COMPOUND = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25)]


@generator("compound_angle")
def compound_angle(rng: random.Random, params: dict[str, Any]) -> Draft:
    (o1, a1, h1), (o2, a2, h2) = rng.sample(_COMPOUND, 2)
    sin_a, cos_a = Fraction(o1, h1), Fraction(a1, h1)
    sin_b, cos_b = Fraction(o2, h2), Fraction(a2, h2)
    kind = rng.choice(["sin+", "sin-", "cos+", "cos-"])
    value = {
        "sin+": sin_a * cos_b + cos_a * sin_b,
        "sin-": sin_a * cos_b - cos_a * sin_b,
        "cos+": cos_a * cos_b - sin_a * sin_b,
        "cos-": cos_a * cos_b + sin_a * sin_b,
    }[kind]
    func, sign = kind[:3], "+" if kind[3] == "+" else "−"
    return Draft(
        display_label=(
            f"A and B are acute angles with sin A = {o1}/{h1} and cos B = {a2}/{h2}. "
            f"Find {func}(A {sign} B)."
        ),
        start=None,
        nodes=[node("s1", "numeric_value", fmt(value), [])],
        final={"expr": fmt(value)},
    )


@generator("complex_arithmetic")
def complex_arithmetic(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rand(rng, [-6, 6], nonzero=True), rand(rng, [-6, 6], nonzero=True)
    c, d = rand(rng, [-5, 5], nonzero=True), rand(rng, [-5, 5], nonzero=True)
    z1 = f"({a}{signed_term(b, 'i')})"
    z2 = f"({c}{signed_term(d, 'i')})"
    kind = rng.choice(params.get("kinds", ["multiply", "divide", "modulus"]))
    if kind == "multiply":
        re_, im = Fraction(a * c - b * d), Fraction(a * d + b * c)
        label, start = f"Write {z1}{z2} in the form a + bi.", f"{z1}*{z2}"
    elif kind == "divide":
        den = c * c + d * d
        re_, im = Fraction(a * c + b * d, den), Fraction(b * c - a * d, den)
        label, start = f"Write {z1} ÷ {z2} in the form a + bi.", f"{z1}/{z2}"
    else:
        k = rng.choice([(3, 4), (5, 12), (6, 8), (1, 1), (2, 3), (1, 2)])
        a, b = k[0] * rng.choice([-1, 1]), k[1] * rng.choice([-1, 1])
        answer = _surd(a * a + b * b)
        return Draft(
            display_label=f"Find the modulus of {a}{signed_term(b, 'i')}.",
            start=None,
            nodes=[
                node(
                    "s1", "expression", f"sqrt({_p(a)}^2 + {_p(b)}^2)", ["s2"], step_type="working"
                ),
                node("s2", "expression", answer, [], ["simplest_exact"]),
            ],
            final={"expr": answer},
        )
    real = fmt(re_) if re_ else ""
    if im == 0:
        answer = real or "0"
    else:
        mag = abs(im)
        imag = "i" if mag == 1 else f"{fmt(mag)} i" if mag.denominator > 1 else f"{fmt(mag)}i"
        if real:
            answer = f"{real} {'-' if im < 0 else '+'} {imag}"
        else:
            answer = f"-{imag}" if im < 0 else imag
    return Draft(
        display_label=label,
        start=start,
        nodes=[node("s1", "expression", answer, [], ["complex_standard"])],
        final={"expr": answer},
    )


@generator("complex_quadratic")
def complex_quadratic(rng: random.Random, params: dict[str, Any]) -> Draft:
    p, q = rand(rng, [-4, 4]), rng.randint(1, 5)
    # Roots p ± qi: x^2 - 2p x + (p^2 + q^2) = 0
    b, c = -2 * p, p * p + q * q
    equation = f"x^2{signed_term(b, 'x') if b else ''}{signed_term(c, '')} = 0"
    imag = "i" if q == 1 else f"{q}i"
    roots = f"{{{p} + {imag}, {p} - {imag}}}" if p else f"{{{imag}, -{imag}}}"
    return Draft(
        display_label=f"Solve {equation}. (Write x = …, x = …)",
        start=None,
        nodes=[node("s1", "set", roots, [])],
        final={"expr": roots},
    )


@generator("linear_inequality")
def linear_inequality(rng: random.Random, params: dict[str, Any]) -> Draft:
    a = rand(rng, [-7, 7], nonzero=True)
    while a in (1, -1):
        a = rand(rng, [-7, 7], nonzero=True)
    b, solution = rand(rng, [-12, 12], nonzero=True), rand(rng, [-8, 8])
    op = rng.choice(["<", "<=", ">", ">="])
    c = a * solution + b
    flipped = {"<": ">", "<=": ">=", ">": "<", ">=": "<="}[op] if a < 0 else op
    start = f"{linear(a, 'x', b)} {op} {c}"
    return Draft(
        display_label=f"Solve {start} for real x.",
        start=start,
        nodes=[
            node("s1", "inequality", f"{linear(a, 'x', 0)} {op} {c - b}", ["s2"]),
            node("s2", "inequality", f"x {flipped} {solution}", [], ["solved_for:x"]),
        ],
        final={"expr": f"x {flipped} {solution}"},
    )


@generator("permutation_combination")
def permutation_combination(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(params.get("kinds", ["perm", "comb", "word"]))
    if kind == "perm":
        n, r = rng.randint(5, 10), rng.randint(2, 4)
        label = f"In how many ways can {r} people be seated in a row of {r} chairs chosen from {n} people?"
        working, value = f"{n}!/({n} - {r})!", perm(n, r)
    elif kind == "comb":
        n, r = rng.randint(5, 12), rng.randint(2, 5)
        label = f"In how many ways can a committee of {r} be chosen from {n} people?"
        working, value = f"{n}!/({r}!*({n} - {r})!)", comb(n, r)
    else:
        word = rng.choice(
            ["APPLE", "BANANA", "LETTER", "SCHOOL", "INDIA", "ALLAHABAD", "COMMITTEE"]
        )
        counts: dict[str, int] = {}
        for ch in word:
            counts[ch] = counts.get(ch, 0) + 1
        repeats = [k for k in counts.values() if k > 1]
        value = factorial(len(word))
        for k in repeats:
            value //= factorial(k)
        denominator = "*".join(f"{k}!" for k in repeats) or "1"
        label = f"How many different arrangements are there of the letters of the word {word}?"
        working = f"{len(word)}!/({denominator})"
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", str(value), [], ["integer"]),
        ],
        final={"expr": str(value)},
    )


@generator("binomial_coefficient")
def binomial_coefficient(rng: random.Random, params: dict[str, Any]) -> Draft:
    n = rng.randint(4, 9)
    a = rand(rng, [-3, 3], nonzero=True)
    k = rng.randint(1, n - 1)
    value = comb(n, k) * a ** (n - k)
    return Draft(
        display_label=f"Find the coefficient of x^{k} in the expansion of (x {'+' if a > 0 else '-'} {abs(a)})^{n}.",
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"binomial({n}, {k})*{_p(a)}^{n - k}",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", str(value), [], ["integer"]),
        ],
        final={"expr": str(value)},
    )


@generator("gp_sum")
def gp_sum(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, r, n = rng.randint(1, 6), rng.choice([2, 3, -2, 4]), rng.randint(4, 8)
    value = a * (r**n - 1) // (r - 1)
    terms = ", ".join(str(a * r**i) for i in range(3))
    return Draft(
        display_label=f"Find the sum of the first {n} terms of the GP {terms}, …",
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"{a}*({_p(r)}^{n} - 1)/({_p(r)} - 1)",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", str(value), [], ["integer"]),
        ],
        final={"expr": str(value)},
    )


@generator("line_point_slope")
def line_point_slope(rng: random.Random, params: dict[str, Any]) -> Draft:
    x1, y1 = rand(rng, [-6, 6]), rand(rng, [-6, 6])
    m = Fraction(rand(rng, [-5, 5], nonzero=True), rng.choice([1, 1, 2, 3]))
    c = y1 - m * x1
    mx = (
        "x"
        if m == 1
        else "-x"
        if m == -1
        else f"{fmt(m)}x"
        if m.denominator == 1
        else f"{fmt(m)} x"
    )
    answer = f"y = {mx}" + (f" + {fmt(c)}" if c > 0 else f" - {fmt(-c)}" if c < 0 else "")
    slope_text = fmt(m)
    return Draft(
        display_label=f"Find the equation of the line through ({x1}, {y1}) with slope {slope_text}, in the form y = mx + c.",
        start=None,
        nodes=[
            node(
                "s1",
                "equation",
                f"y - {_p(y1)} = {slope_text}*(x - {_p(x1)})",
                ["s2"],
                step_type="working",
            ),
            node("s2", "equation", answer, [], ["solved_for:y"]),
        ],
        final={"expr": answer},
    )


@generator("point_line_distance")
def point_line_distance(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rng.choice([(3, 4), (5, 12), (1, 1), (1, 2), (2, 1), (8, 15), (4, 3)])
    a, b = a * rng.choice([-1, 1]), b * rng.choice([-1, 1])
    c = rand(rng, [-12, 12])
    x0, y0 = rand(rng, [-5, 5]), rand(rng, [-5, 5])
    num = abs(a * x0 + b * y0 + c)
    while num == 0:
        x0 += 1
        num = abs(a * x0 + b * y0 + c)
    norm2 = a * a + b * b
    root = isqrt(norm2)
    if root * root == norm2:
        value = Fraction(num, root)
        answer = fmt(value)
        forms = ["reduced_fraction"]
    else:
        # num/√n = num·√n/n, simplified
        g = gcd(num, norm2)
        answer = (
            f"{num // g}sqrt({norm2})/{norm2 // g}"
            if norm2 // g != 1
            else f"{num // g}sqrt({norm2})"
        )
        answer = answer.replace("1sqrt", "sqrt") if answer.startswith("1sqrt") else answer
        forms = ["simplest_exact"]
    line = f"{linear(a, 'x', 0)}{signed_term(b, 'y')}{signed_term(c, '') if c else ''} = 0"
    return Draft(
        display_label=f"Find the distance of the point ({x0}, {y0}) from the line {line}.",
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"abs({a}*{_p(x0)} + {b}*{_p(y0)} + {_p(c)})/sqrt({_p(a)}^2 + {_p(b)}^2)",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", answer, [], forms),
        ],
        final={"expr": answer},
    )


@generator("conic_features")
def conic_features(rng: random.Random, params: dict[str, Any]) -> Draft:
    if rng.random() < 0.5:
        h, k, r = rand(rng, [-6, 6]), rand(rng, [-6, 6]), rng.randint(1, 7)
        c = h * h + k * k - r * r
        equation = f"x^2 + y^2{signed_term(-2 * h, 'x') if h else ''}{signed_term(-2 * k, 'y') if k else ''}{signed_term(c, '') if c else ''} = 0"
        return Draft(
            display_label=f"Find the centre of the circle {equation}, as (h, k).",
            start=None,
            nodes=[node("s1", "tuple", f"({h}, {k})", [])],
            final={"expr": f"({h}, {k})"},
        )
    a = rand(rng, [-6, 6], nonzero=True)
    if rng.random() < 0.5:
        return Draft(
            display_label=f"Find the focus of the parabola y^2 = {4 * a}x, as (x, y).",
            start=None,
            nodes=[node("s1", "tuple", f"({a}, 0)", [])],
            final={"expr": f"({a}, 0)"},
        )
    return Draft(
        display_label=f"Find the length of the latus rectum of the parabola y^2 = {4 * a}x.",
        start=None,
        nodes=[node("s1", "numeric_value", str(abs(4 * a)), [])],
        final={"expr": str(abs(4 * a))},
    )


@generator("distance_3d")
def distance_3d(rng: random.Random, params: dict[str, Any]) -> Draft:
    p = [rand(rng, [-5, 5]) for _ in range(3)]
    q = [rand(rng, [-5, 5]) for _ in range(3)]
    while p == q:
        q[0] += 1
    sq = sum((b - a) ** 2 for a, b in zip(p, q, strict=True))
    answer = _surd(sq)
    working = "sqrt(" + " + ".join(f"({b} - {_p(a)})^2" for a, b in zip(p, q, strict=True)) + ")"
    return Draft(
        display_label=f"Find the distance between P({p[0]}, {p[1]}, {p[2]}) and Q({q[0]}, {q[1]}, {q[2]}).",
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", answer, [], ["simplest_exact"]),
        ],
        final={"expr": answer},
    )


@generator("limit_value")
def limit_value(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(["factor", "power", "sin"])
    if kind == "factor":
        a = rand(rng, [-6, 6], nonzero=True)
        label = f"Evaluate the limit as x → {a} of (x^2 - {a * a})/(x {'-' if a > 0 else '+'} {abs(a)})."
        value = Fraction(2 * a)
    elif kind == "power":
        a, n = rng.randint(1, 4), rng.randint(2, 6)
        label = f"Evaluate the limit as x → {a} of (x^{n} - {a**n})/(x - {a})."
        value = Fraction(n * a ** (n - 1))
    else:
        k, m = rng.randint(2, 9), rng.randint(2, 9)
        label = f"Evaluate the limit as x → 0 of sin({k}x)/({m}x)."
        value = Fraction(k, m)
    return Draft(
        display_label=label,
        start=None,
        nodes=[node("s1", "numeric_value", fmt(value), [])],
        final={"expr": fmt(value)},
    )


@generator("derivative")
def derivative(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(params.get("kinds", ["polynomial", "product"]))
    if kind == "polynomial":
        terms = sorted({rng.randint(1, 6) for _ in range(3)}, reverse=True)
        coeffs = [rand(rng, [-7, 7], nonzero=True) for _ in terms]
        c0 = rand(rng, [-9, 9])
        f = "".join(
            (f"{c}x^{e}" if i == 0 else signed_term(c, f"x^{e}"))
            if e > 1
            else (f"{c}x" if i == 0 else signed_term(c, "x"))
            for i, (c, e) in enumerate(zip(coeffs, terms, strict=True))
        ) + (signed_term(c0, "") if c0 else "")
        parts = []
        for c, e in zip(coeffs, terms, strict=True):
            dc, de = c * e, e - 1
            body = "" if de == 0 else "x" if de == 1 else f"x^{de}"
            parts.append((dc, body))
        answer = "".join(
            (f"{dc}{body}" if i == 0 else signed_term(dc, body))
            for i, (dc, body) in enumerate(parts)
        )
        forms = ["expanded", "collected"]
    else:
        n = rng.randint(2, 4)
        func = rng.choice(["sin(x)", "cos(x)"])
        f = f"x^{n}*{func}"
        d_func = "cos(x)" if func == "sin(x)" else "-sin(x)"
        lower = "x" if n == 2 else f"x^{n - 1}"
        answer = (
            f"{n}{lower}*{func} + x^{n}*{d_func}"
            if d_func[0] != "-"
            else f"{n}{lower}*{func} - x^{n}*sin(x)"
        )
        forms = []
    return Draft(
        display_label=f"Differentiate {f.replace('*', ' ')} with respect to x.",
        start=None,
        nodes=[node("s1", "expression", answer, [], forms)],
        final={"expr": answer},
    )


@generator("variance")
def variance(rng: random.Random, params: dict[str, Any]) -> Draft:
    n = rng.choice([4, 5, 6])
    while True:
        data = [rng.randint(2, 20) for _ in range(n)]
        if sum(data) % n == 0 and len(set(data)) > 1:
            break
    mean = sum(data) // n
    var = Fraction(sum((x - mean) ** 2 for x in data), n)
    squares = " + ".join(f"({x} - {mean})^2" for x in data)
    return Draft(
        display_label=f"Find the variance of: {', '.join(map(str, data))} (the mean is {mean}).",
        start=None,
        nodes=[
            node("s1", "expression", f"({squares})/{n}", ["s2"], step_type="working"),
            node("s2", "expression", fmt(var), [], ["reduced_fraction"]),
        ],
        final={"expr": fmt(var)},
    )


@generator("probability_union")
def probability_union(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        den = rng.choice([10, 12, 20, 24, 30, 40])
        pa, pb = rng.randint(2, den // 2), rng.randint(2, den // 2)
        pab = rng.randint(1, min(pa, pb) - 1) if min(pa, pb) > 1 else 0
        if pab and pa + pb - pab <= den:
            break
    a, b, ab = Fraction(pa, den), Fraction(pb, den), Fraction(pab, den)
    union = a + b - ab
    return Draft(
        display_label=f"P(A) = {fmt(a)}, P(B) = {fmt(b)} and P(A and B) = {fmt(ab)}. Find P(A or B).",
        start=None,
        nodes=[
            node(
                "s1", "expression", f"{fmt(a)} + {fmt(b)} - {fmt(ab)}", ["s2"], step_type="working"
            ),
            node("s2", "expression", fmt(union), [], ["reduced_fraction"]),
        ],
        final={"expr": fmt(union)},
    )
