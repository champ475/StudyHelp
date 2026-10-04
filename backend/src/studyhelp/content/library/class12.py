"""Class 12 generators (ARCHITECTURE.md D106): composition of functions,
principal values, matrix arithmetic and inverses, determinants, chain
rule, rates and extrema, indefinite and definite integrals, area under a
curve, differential equations, vectors (î ĵ k̂), angles between lines,
linear programming at corner points, conditional probability and Bayes.

Matrices are answered as `[[a, b], [c, d]]` (the editor's matrix
template), integrals as `F(x) + C`."""

from __future__ import annotations

import random
from collections.abc import Sequence
from fractions import Fraction
from math import isqrt
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, fmt, generator, rand, signed_term


def _p(n: int | Fraction) -> str:
    text = fmt(n) if isinstance(n, Fraction) else str(n)
    return f"({text})" if n < 0 else text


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


def _matrix(rows: Sequence[Sequence[Fraction | int]]) -> str:
    return "[" + ", ".join("[" + ", ".join(fmt(Fraction(e)) for e in r) + "]" for r in rows) + "]"


def _poly(coeffs: dict[int, int], var: str = "x") -> str:
    """{2: 3, 1: -2, 0: 5} → `3x^2 - 2x + 5`."""
    out = ""
    for power in sorted(coeffs, reverse=True):
        c = coeffs[power]
        if c == 0:
            continue
        body = "" if power == 0 else var if power == 1 else f"{var}^{power}"
        if not out:
            out = f"-{body}" if c == -1 and body else body if c == 1 and body else f"{c}{body}"
        else:
            out += signed_term(c, body)
    return out or "0"


@generator("compose_functions")
def compose_functions(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rand(rng, [-4, 4], nonzero=True), rand(rng, [-6, 6])
    p, q = rand(rng, [-3, 3], nonzero=True), rand(rng, [-5, 5])
    f = _poly({2: 1, 0: b}) if rng.random() < 0.5 else _poly({1: a, 0: b})
    g = _poly({1: p, 0: q})
    if "x^2" in f:
        composed = _poly({2: p * p, 1: 2 * p * q, 0: q * q + b})
    else:
        composed = _poly({1: a * p, 0: a * q + b})
    return Draft(
        display_label=f"f(x) = {f} and g(x) = {g}. Find f(g(x)), expanded.",
        start=None,
        nodes=[node("s1", "expression", composed, [], ["expanded", "collected"])],
        final={"expr": composed},
    )


_PRINCIPAL = [
    ("arcsin(1/2)", "pi/6"),
    ("arccos(1/2)", "pi/3"),
    ("arctan(1)", "pi/4"),
    ("arcsin(-1/2)", "-pi/6"),
    ("arccos(-1/2)", "2pi/3"),
    ("arctan(sqrt(3))", "pi/3"),
    ("arccos(0)", "pi/2"),
    ("arcsin(sqrt(3)/2)", "pi/3"),
    ("arctan(-1)", "-pi/4"),
    ("arccos(-1)", "pi"),
]


@generator("principal_value")
def principal_value(rng: random.Random, params: dict[str, Any]) -> Draft:
    expression, value = _PRINCIPAL[int(params.get("_index", 0)) % len(_PRINCIPAL)]
    shown = (
        expression.replace("arcsin", "sin⁻¹").replace("arccos", "cos⁻¹").replace("arctan", "tan⁻¹")
    )
    return Draft(
        display_label=f"Find the principal value of {shown} (in radians).",
        start=expression,
        nodes=[node("s1", "expression", value, [], ["simplest_exact"])],
        final={"expr": value},
    )


def _rand_matrix(rng: random.Random, n: int = 2) -> list[list[int]]:
    return [[rand(rng, [-5, 6]) for _ in range(n)] for _ in range(n)]


@generator("matrix_arithmetic")
def matrix_arithmetic(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = _rand_matrix(rng), _rand_matrix(rng)
    op = rng.choice(params.get("ops", ["add", "multiply", "scalar"]))
    if op == "add":
        result = [[a[i][j] + b[i][j] for j in range(2)] for i in range(2)]
        label = f"A = {_matrix(a)} and B = {_matrix(b)}. Find A + B."
    elif op == "multiply":
        result = [[sum(a[i][k] * b[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
        label = f"A = {_matrix(a)} and B = {_matrix(b)}. Find AB."
    else:
        k = rand(rng, [-4, 5], nonzero=True)
        result = [[k * a[i][j] - b[i][j] for j in range(2)] for i in range(2)]
        label = f"A = {_matrix(a)} and B = {_matrix(b)}. Find {k}A − B."
    answer = _matrix(result)
    return Draft(
        display_label=label + " (Use the matrix template.)",
        start=None,
        nodes=[node("s1", "tuple", answer, [])],
        final={"expr": answer},
    )


@generator("determinant")
def determinant(rng: random.Random, params: dict[str, Any]) -> Draft:
    if rng.random() < 0.6:
        m = _rand_matrix(rng)
        value = m[0][0] * m[1][1] - m[0][1] * m[1][0]
        working = f"{_p(m[0][0])}*{_p(m[1][1])} - {_p(m[0][1])}*{_p(m[1][0])}"
    else:
        m = [[rand(rng, [-3, 4]) for _ in range(3)] for _ in range(3)]
        value = (
            m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
        )
        working = (
            f"{_p(m[0][0])}*({_p(m[1][1])}*{_p(m[2][2])} - {_p(m[1][2])}*{_p(m[2][1])})"
            f" - {_p(m[0][1])}*({_p(m[1][0])}*{_p(m[2][2])} - {_p(m[1][2])}*{_p(m[2][0])})"
            f" + {_p(m[0][2])}*({_p(m[1][0])}*{_p(m[2][1])} - {_p(m[1][1])}*{_p(m[2][0])})"
        )
    return Draft(
        display_label=f"Find the determinant of {_matrix(m)}.",
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", str(value), [], ["integer"]),
        ],
        final={"expr": str(value)},
    )


@generator("matrix_inverse")
def matrix_inverse(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        m = _rand_matrix(rng)
        det = m[0][0] * m[1][1] - m[0][1] * m[1][0]
        if det != 0:
            break
    inverse = [
        [Fraction(m[1][1], det), Fraction(-m[0][1], det)],
        [Fraction(-m[1][0], det), Fraction(m[0][0], det)],
    ]
    answer = _matrix(inverse)
    return Draft(
        display_label=f"Find the inverse of A = {_matrix(m)}. (Use the matrix template.)",
        start=None,
        nodes=[
            node("s1", "numeric_value", str(det), ["s2"], step_type="working"),
            node("s2", "tuple", answer, []),
        ],
        final={"expr": answer},
    )


@generator("chain_rule")
def chain_rule(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rand(rng, [2, 6]), rand(rng, [-7, 7], nonzero=True)
    inner = f"{a}x{signed_term(b, '')}"
    kind = rng.choice(["sin", "cos", "exp", "power", "log"])
    if kind == "sin":
        f, answer = f"sin({inner})", f"{a}*cos({inner})"
    elif kind == "cos":
        f, answer = f"cos({inner})", f"-{a}*sin({inner})"
    elif kind == "exp":
        f, answer = f"e^({inner})", f"{a}*e^({inner})"
    elif kind == "log":
        f, answer = f"ln({inner})", f"{a}/({inner})"
    else:
        n = rng.randint(3, 6)
        f, answer = f"({inner})^{n}", f"{n * a}*({inner})^{n - 1}"
    return Draft(
        display_label=f"Differentiate {f} with respect to x.",
        start=None,
        nodes=[node("s1", "expression", answer, [], [])],
        final={"expr": answer},
    )


@generator("derivative_application")
def derivative_application(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(["slope", "extremum", "rate"])
    if kind == "slope":
        a, b, c = rand(rng, [-3, 3], nonzero=True), rand(rng, [-6, 6]), rand(rng, [-9, 9])
        x0 = rand(rng, [-4, 4])
        curve = _poly({3: a, 1: b, 0: c})
        value = 3 * a * x0 * x0 + b
        label = f"Find the slope of the tangent to y = {curve} at x = {x0}."
        working = f"3*{_p(a)}*{_p(x0)}^2 + {_p(b)}"
    elif kind == "extremum":
        a = rand(rng, [-4, 4], nonzero=True)
        x0 = rand(rng, [-5, 5])
        k = rand(rng, [-10, 10])
        # f(x) = a(x - x0)^2 + k  →  expanded
        curve = _poly({2: a, 1: -2 * a * x0, 0: a * x0 * x0 + k})
        word = "minimum" if a > 0 else "maximum"
        value = k
        label = f"Find the {word} value of f(x) = {curve}."
        working = f"{_p(a)}*{_p(x0)}^2 + {_p(-2 * a * x0)}*{_p(x0)} + {_p(a * x0 * x0 + k)}"
    else:
        r = rng.randint(2, 12)
        label = f"Find the rate of change of the area of a circle with respect to its radius when r = {r} cm (in terms of π)."
        answer = f"{2 * r}pi"
        return Draft(
            display_label=label,
            start=None,
            nodes=[
                node("s1", "expression", f"2*pi*{r}", ["s2"], step_type="working"),
                node("s2", "expression", answer, [], ["simplest_exact"]),
            ],
            final={"expr": answer},
        )
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", str(value), [], ["integer"]),
        ],
        final={"expr": str(value)},
    )


@generator("indefinite_integral")
def indefinite_integral(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(params.get("kinds", ["polynomial", "trig", "exp", "reciprocal"]))
    if kind == "polynomial":
        powers = sorted(rng.sample(range(0, 5), 3), reverse=True)
        coeffs = {p: rand(rng, [-6, 6], nonzero=True) * (p + 1) for p in powers}
        integrand = _poly(coeffs)
        anti = _poly({p + 1: c // (p + 1) for p, c in coeffs.items()})
    elif kind == "trig":
        k = rand(rng, [2, 5])
        if rng.random() < 0.5:
            integrand, anti = f"cos({k}x)", f"sin({k}x)/{k}"
        else:
            integrand, anti = f"sin({k}x)", f"-cos({k}x)/{k}"
    elif kind == "exp":
        k = rand(rng, [2, 5])
        integrand, anti = f"e^({k}x)", f"e^({k}x)/{k}"
    else:
        k = rand(rng, [2, 7])
        integrand, anti = f"{k}/x", f"{k}*ln(abs(x))"
    answer = f"{anti} + C"
    return Draft(
        display_label=f"Integrate {integrand} with respect to x. (Remember + C.)",
        start=None,
        nodes=[node("s1", "antiderivative", answer, [])],
        final={"expr": answer},
    )


@generator("definite_integral")
def definite_integral(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = sorted(rng.sample(range(-2, 5), 2))
    p, q = rand(rng, [1, 4]), rand(rng, [-5, 5])
    # ∫ (p x^2 + q) dx from a to b
    value = Fraction(p * (b**3 - a**3), 3) + q * (b - a)
    integrand = _poly({2: p, 0: q})
    curve_area = params.get("area", False)
    label = (
        f"Find the area under y = {integrand} between x = {a} and x = {b}."
        if curve_area and q >= 0 and a >= 0
        else f"Evaluate the integral of {integrand} from x = {a} to x = {b}."
    )
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node(
                "s1",
                "expression",
                f"({p}*{_p(b)}^3/3 + {_p(q)}*{_p(b)}) - ({p}*{_p(a)}^3/3 + {_p(q)}*{_p(a)})",
                ["s2"],
                step_type="working",
            ),
            node("s2", "expression", fmt(value), [], ["reduced_fraction"]),
        ],
        final={"expr": fmt(value)},
    )


@generator("differential_equation")
def differential_equation(rng: random.Random, params: dict[str, Any]) -> Draft:
    kind = rng.choice(["order", "general"])
    if kind == "order":
        items = [
            ("d²y/dx² + 3 dy/dx + 2y = 0", 2),
            ("(dy/dx)³ + y = x", 1),
            ("d³y/dx³ - x dy/dx = 0", 3),
            ("y' + 5y = 0", 1),
            ("y'' + y = sin x", 2),
        ]
        equation, order = rng.choice(items)
        return Draft(
            display_label=f"What is the order of the differential equation {equation}?",
            start=None,
            nodes=[node("s1", "numeric_value", str(order), [])],
            final={"expr": str(order)},
        )
    a, b = rand(rng, [1, 4]), rand(rng, [-6, 6], nonzero=True)
    rhs = _poly({2: 3 * a, 0: b})
    anti = _poly({3: a, 1: b})
    answer = f"y = {anti} + C"
    return Draft(
        display_label=f"Find the general solution of dy/dx = {rhs}. (Write y = … + C.)",
        start=None,
        nodes=[node("s1", "antiderivative", answer, [])],
        final={"expr": answer},
    )


def _vec(a: int, b: int, c: int) -> str:
    out = ""
    for coeff, unit in ((a, "ihat"), (b, "jhat"), (c, "khat")):
        if coeff == 0:
            continue
        if not out:
            out = unit if coeff == 1 else f"-{unit}" if coeff == -1 else f"{coeff}{unit}"
        else:
            out += signed_term(coeff, unit)
    return out or "0"


@generator("vector_operation")
def vector_operation(rng: random.Random, params: dict[str, Any]) -> Draft:
    a = [rand(rng, [-5, 5]) for _ in range(3)]
    b = [rand(rng, [-5, 5]) for _ in range(3)]
    while not any(a):
        a[0] = 1
    while not any(b):
        b[1] = 2
    kind = rng.choice(params.get("kinds", ["magnitude", "dot", "cross", "sum"]))
    va, vb = _vec(*a), _vec(*b)
    if kind == "magnitude":
        answer = _surd(sum(x * x for x in a))
        return Draft(
            display_label=f"Find the magnitude of a = {va}.",
            start=None,
            nodes=[
                node(
                    "s1",
                    "expression",
                    "sqrt(" + " + ".join(f"{_p(x)}^2" for x in a) + ")",
                    ["s2"],
                    step_type="working",
                ),
                node("s2", "expression", answer, [], ["simplest_exact"]),
            ],
            final={"expr": answer},
        )
    if kind == "dot":
        value = sum(x * y for x, y in zip(a, b, strict=True))
        return Draft(
            display_label=f"Find a · b for a = {va} and b = {vb}.",
            start=None,
            nodes=[
                node(
                    "s1",
                    "expression",
                    " + ".join(f"{_p(x)}*{_p(y)}" for x, y in zip(a, b, strict=True)),
                    ["s2"],
                    step_type="working",
                ),
                node("s2", "expression", str(value), [], ["integer"]),
            ],
            final={"expr": str(value)},
        )
    if kind == "cross":
        c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
        label = f"Find a × b for a = {va} and b = {vb}."
    else:
        c = [x + y for x, y in zip(a, b, strict=True)]
        label = f"Find a + b for a = {va} and b = {vb}."
    answer = _vec(*c)
    return Draft(
        display_label=label,
        start=None,
        nodes=[node("s1", "expression", answer, [], ["expanded", "collected"])],
        final={"expr": answer},
    )


@generator("angle_between_lines")
def angle_between_lines(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        a = [rand(rng, [-3, 3]) for _ in range(3)]
        b = [rand(rng, [-3, 3]) for _ in range(3)]
        na, nb = sum(x * x for x in a), sum(x * x for x in b)
        if na and nb and isqrt(na * nb) ** 2 == na * nb:
            break
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    cos = Fraction(abs(dot), isqrt(na * nb))
    return Draft(
        display_label=(
            f"Two lines have direction ratios {a[0]}, {a[1]}, {a[2]} and {b[0]}, {b[1]}, {b[2]}. "
            "Find cos θ for the angle θ between them."
        ),
        start=None,
        nodes=[node("s1", "numeric_value", fmt(cos), [])],
        final={"expr": fmt(cos)},
    )


@generator("lpp_corner")
def lpp_corner(rng: random.Random, params: dict[str, Any]) -> Draft:
    corners = [
        (0, 0),
        (rng.randint(3, 8), 0),
        (rng.randint(1, 4), rng.randint(2, 5)),
        (0, rng.randint(3, 8)),
    ]
    p, q = rng.randint(1, 9), rng.randint(1, 9)
    goal = rng.choice(["maximum", "minimum"])
    values = [p * x + q * y for x, y in corners]
    value = max(values) if goal == "maximum" else min(v for v in values if v > 0)
    corner_text = ", ".join(f"({x}, {y})" for x, y in corners)
    scope = "" if goal == "maximum" else " other than at the origin"
    return Draft(
        display_label=(
            f"The feasible region of an LPP has corner points {corner_text}. Find the {goal} "
            f"value of Z = {p}x + {q}y{scope}."
        ),
        start=None,
        nodes=[node("s1", "numeric_value", str(value), [])],
        final={"expr": str(value)},
    )


@generator("conditional_probability")
def conditional_probability(rng: random.Random, params: dict[str, Any]) -> Draft:
    if rng.random() < 0.5:
        den = rng.choice([10, 12, 20])
        pb = rng.randint(3, den - 2)
        pab = rng.randint(1, pb - 1)
        b, ab = Fraction(pb, den), Fraction(pab, den)
        value = ab / b
        label = f"P(B) = {fmt(b)} and P(A and B) = {fmt(ab)}. Find P(A | B)."
        working = f"({fmt(ab)})/({fmt(b)})"
    else:
        r1, b1 = rng.randint(1, 6), rng.randint(1, 6)
        r2, b2 = rng.randint(1, 6), rng.randint(1, 6)
        p_red = Fraction(1, 2) * Fraction(r1, r1 + b1) + Fraction(1, 2) * Fraction(r2, r2 + b2)
        value = Fraction(1, 2) * Fraction(r1, r1 + b1) / p_red
        label = (
            f"Bag I has {r1} red and {b1} black balls; bag II has {r2} red and {b2} black. A bag is "
            "chosen at random and a ball drawn from it is red. Find the probability it came from bag I."
        )
        working = f"(1/2*{r1}/{r1 + b1})/(1/2*{r1}/{r1 + b1} + 1/2*{r2}/{r2 + b2})"
    return Draft(
        display_label=label,
        start=None,
        nodes=[
            node("s1", "expression", working, ["s2"], step_type="working"),
            node("s2", "expression", fmt(value), [], ["reduced_fraction"]),
        ],
        final={"expr": fmt(value)},
    )
