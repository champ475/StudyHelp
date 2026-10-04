"""Class 7 number generators (ARCHITECTURE.md D99): Indian place value,
order of operations, decimals, fraction ×/÷, integer ×/÷, HCF/LCM,
parity. Numeric answers that allow working are `expression` + form."""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction
from math import gcd
from typing import Any

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, fmt, generator
from studyhelp.mathexpr.equivalence import exactify
from studyhelp.mathexpr.text_parser import parse_text_expr


def _paren(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


@generator("indian_place_value")
def indian_place_value(rng: random.Random, params: dict[str, Any]) -> Draft:
    """'How many thousands make 3 lakh?' style conversions."""
    units = {"thousand": 1_000, "lakh": 100_000, "crore": 10_000_000}
    big, small = rng.choice([("lakh", "thousand"), ("crore", "lakh"), ("crore", "thousand")])
    k = rng.randint(2, 9)
    answer = k * units[big] // units[small]
    return Draft(
        display_label=f"How many {small}s make {k} {big}?",
        start=None,
        nodes=[node("s1", "numeric_value", str(answer), [])],
        final={"expr": str(answer)},
    )


@generator("large_number_add_sub")
def large_number_add_sub(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rng.randint(100_000, 9_999_999), rng.randint(10_000, 999_999)
    op = rng.choice(["+", "-"])
    start = f"{a} {op} {b}"
    value = a + b if op == "+" else a - b
    return Draft(
        display_label=f"Find {start}",
        start=start,
        nodes=[node("s1", "expression", str(value), [], ["number"])],
        final={"expr": str(value)},
    )


_EXPRESSION_SHAPES = (
    "{a} - ({b} + {c})",
    "{a} + {b} * {c}",
    "({a} + {b}) * {c}",
    "{a} * {b} - {c} * {d}",
    "{a} - {b} - {c}",
    "({a} - {b}) * ({c} + {d})",
)


@generator("evaluate_arithmetic")
def evaluate_arithmetic(rng: random.Random, params: dict[str, Any]) -> Draft:
    shape = rng.choice(_EXPRESSION_SHAPES)
    values = {k: rng.randint(2, 15) for k in "abcd"}
    values["a"] += 20
    start = shape.format(**values)
    value = int(exactify(parse_text_expr(start)))  # CAS, never eval (D24)
    return Draft(
        display_label=f"Find the value of {start.replace('*', '×')}",
        start=start,
        nodes=[node("s1", "expression", str(value), [], ["number"])],
        final={"expr": str(value)},
    )


def _dec(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    return text


@generator("decimal_arithmetic")
def decimal_arithmetic(rng: random.Random, params: dict[str, Any]) -> Draft:
    ops = params.get("ops", ["+", "-"])
    op = rng.choice(ops)
    a = Decimal(rng.randint(100, 9999)) / Decimal(rng.choice([10, 100]))
    if op in "+-":
        b = Decimal(rng.randint(10, 999)) / Decimal(rng.choice([10, 100]))
        if op == "-" and b > a:
            a, b = b, a
        value = a + b if op == "+" else a - b
    elif op == "*":
        b = Decimal(rng.randint(2, 30)) / Decimal(rng.choice([1, 10]))
        value = a * b
    else:  # "/"
        b = Decimal(rng.choice([2, 4, 5, 8, 10]))
        value = a / b
    start = f"{_dec(a)} {op} {_dec(b)}"
    return Draft(
        display_label=f"Find {start.replace('*', '×').replace('/', '÷')}",
        start=start,
        nodes=[node("s1", "expression", _dec(value), [], ["decimal"])],
        final={"expr": _dec(value)},
    )


@generator("fraction_mul_div")
def fraction_mul_div(rng: random.Random, params: dict[str, Any]) -> Draft:
    """`a/b × c/d` → reduced; `a/b ÷ c/d` → multiply by the reciprocal
    (working step) → reduced."""
    op = rng.choice(params.get("ops", ["*", "/"]))
    b, d = rng.randint(2, 9), rng.randint(2, 9)
    a, c = rng.randint(1, 9), rng.randint(1, 9)
    x, y = Fraction(a, b), Fraction(c, d)
    result = x * y if op == "*" else x / y
    form = "integer" if result.denominator == 1 else "reduced_fraction"
    if op == "*":
        start = f"{a}/{b} * {c}/{d}"
        nodes = [node("s1", "expression", fmt(result), [], [form])]
    else:
        start = f"({a}/{b}) / ({c}/{d})"
        nodes = [
            node("s1", "expression", f"{a}/{b} * {d}/{c}", ["s2"], ["fraction_product"]),
            node("s2", "expression", fmt(result), [], [form]),
        ]
    shown = f"{a}/{b} {'×' if op == '*' else '÷'} {c}/{d}"
    return Draft(
        display_label=f"Find {shown}",
        start=start,
        nodes=nodes,
        final={"expr": fmt(result)},
    )


@generator("integer_mul_div")
def integer_mul_div(rng: random.Random, params: dict[str, Any]) -> Draft:
    a, b = rng.randint(2, 12), rng.randint(2, 12)
    sa, sb = rng.choice([(-1, 1), (1, -1), (-1, -1)])
    if rng.random() < 0.5:
        start = f"{_paren(sa * a)} * {_paren(sb * b)}"
        value = sa * a * sb * b
        shown = start.replace("*", "×")
    else:
        dividend = sa * a * b
        start = f"{_paren(dividend)} / {_paren(sb * b)}"
        value = dividend // (sb * b)
        shown = start.replace("/", "÷")
    return Draft(
        display_label=f"Find {shown}",
        start=start,
        nodes=[node("s1", "expression", str(value), [], ["number"])],
        final={"expr": str(value)},
    )


@generator("hcf_lcm")
def hcf_lcm(rng: random.Random, params: dict[str, Any]) -> Draft:
    which = rng.choice(params.get("which", ["HCF", "LCM"]))
    while True:
        a, b = rng.randint(6, 60), rng.randint(6, 60)
        if a != b and gcd(a, b) > 1:
            break
    value = gcd(a, b) if which == "HCF" else a * b // gcd(a, b)
    return Draft(
        display_label=f"Find the {which} of {a} and {b}",
        start=None,
        nodes=[node("s1", "numeric_value", str(value), [])],
        final={"expr": str(value)},
    )


@generator("parity_rule")
def parity_rule(rng: random.Random, params: dict[str, Any]) -> Draft:
    p, q = rng.choice(["odd", "even"]), rng.choice(["odd", "even"])
    op = rng.choice(["sum", "product"])
    odd_result = (p != q) if op == "sum" else (p == q == "odd")
    answer = "odd" if odd_result else "even"
    return Draft(
        display_label=f"Is the {op} of an {p} number and an {q} number odd or even?",
        start=None,
        nodes=[node("s1", "choice", answer, [], choices=["odd", "even"])],
        final={"answer": answer},
    )
