"""Number and arithmetic generators (Classes 6–8 and reused later): integers,
fractions, factorisation, sequences, digit play (ARCHITECTURE.md D99).

Convention used throughout the library: a numeric answer that the student
may *work towards* is an `expression` node with the `number` (or a stricter)
form — intermediate lines are accepted as valid transforms of
`given.start`, and only a stated number finishes the step. A one-shot fact
("next term?") is a `numeric_value` node."""

from __future__ import annotations

import random
from fractions import Fraction
from math import gcd
from typing import Any

import sympy

from studyhelp.content.builders import node
from studyhelp.content.generators import Draft, fmt, generator, rand


def _paren(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


@generator("integer_add_sub")
def integer_add_sub(rng: random.Random, params: dict[str, Any]) -> Draft:
    """`(−7) − (−3)`, `5 + (−9)`, … → a single integer. Free working
    allowed (e.g. rewriting subtraction of a negative as addition)."""
    lo, hi = params.get("range", [-20, 20])
    while True:
        a, b = rng.randint(lo, hi), rng.randint(lo, hi)
        if a and b and (a < 0 or b < 0):
            break
    op = rng.choice(["+", "-"])
    start = f"{_paren(a)} {op} {_paren(b)}"
    value = a + b if op == "+" else a - b
    return Draft(
        display_label=f"Find {start}",
        start=start,
        nodes=[node("s1", "expression", str(value), [], ["number"])],
        final={"expr": str(value)},
    )


def _lcm(a: int, b: int) -> int:
    return a * b // gcd(a, b)


@generator("fraction_add_sub")
def fraction_add_sub(rng: random.Random, params: dict[str, Any]) -> Draft:
    """`a/b ± c/d` (unlike denominators) → rewrite over a common
    denominator → reduced answer."""
    dens = params.get("denominators", [2, 3, 4, 5, 6, 8, 9, 10, 12])
    while True:
        b, d = rng.sample(dens, 2)
        a, c = rng.randint(1, b - 1), rng.randint(1, d - 1)
        op = rng.choice(params.get("ops", ["+", "-"]))
        result = Fraction(a, b) + Fraction(c, d) if op == "+" else Fraction(a, b) - Fraction(c, d)
        if result > 0 and b != d:
            break
    lcd = _lcm(b, d)
    start = f"{a}/{b} {op} {c}/{d}"
    common = f"{a * lcd // b}/{lcd} {op} {c * lcd // d}/{lcd}"
    answer_form = "integer" if result.denominator == 1 else "reduced_fraction"
    return Draft(
        display_label=f"Find {start}",
        start=start,
        nodes=[
            node("s1", "expression", common, ["s2"], ["common_denominator"]),
            node("s2", "expression", fmt(result), [], [answer_form]),
        ],
        final={"expr": fmt(result)},
    )


@generator("simplest_form")
def simplest_form(rng: random.Random, params: dict[str, Any]) -> Draft:
    while True:
        p, q = rng.randint(1, 9), rng.randint(2, 12)
        k = rng.randint(2, 6)
        if gcd(p, q) == 1 and p < q:
            break
    start = f"{p * k}/{q * k}"
    return Draft(
        display_label=f"Write {start} in its simplest form",
        start=start,
        nodes=[node("s1", "expression", f"{p}/{q}", [], ["reduced_fraction"])],
        final={"expr": f"{p}/{q}"},
    )


@generator("prime_factorisation")
def prime_factorisation(rng: random.Random, params: dict[str, Any]) -> Draft:
    primes = params.get("primes", [2, 3, 5, 7])
    while True:
        factors = sorted(rng.choice(primes) for _ in range(rng.randint(3, 5)))
        n = 1
        for f in factors:
            n *= f
        if 20 <= n <= params.get("max", 500):
            break
    counts: dict[int, int] = {}
    for f in factors:
        counts[f] = counts.get(f, 0) + 1
    answer = " * ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in sorted(counts.items()))
    return Draft(
        display_label=f"Write the prime factorisation of {n}",
        start=str(n),
        nodes=[node("s1", "expression", answer, [], ["prime_factorization"])],
        final={"expr": answer},
    )


@generator("prime_or_composite")
def prime_or_composite(rng: random.Random, params: dict[str, Any]) -> Draft:
    n = rng.randint(*params.get("range", [11, 99]))
    answer = "prime" if sympy.isprime(n) else "composite"
    return Draft(
        display_label=f"Is {n} prime or composite?",
        start=None,
        nodes=[node("s1", "choice", answer, [], choices=["prime", "composite"])],
        final={"answer": answer},
    )


@generator("digit_sum")
def digit_sum(rng: random.Random, params: dict[str, Any]) -> Draft:
    n = rng.randint(*params.get("range", [1000, 99999]))
    total = sum(int(d) for d in str(n))
    return Draft(
        display_label=f"What is the sum of the digits of {n}?",
        start=None,
        nodes=[node("s1", "numeric_value", str(total), [])],
        final={"expr": str(total)},
    )


@generator("sequence_next")
def sequence_next(rng: random.Random, params: dict[str, Any]) -> Draft:
    """`family`: arithmetic (difference step, then next term), squares,
    triangular, odd_sum (1 + 3 + 5 + … = n²)."""
    family = params.get("family", "arithmetic")
    if family == "arithmetic":
        a, d, n = rand(rng, [1, 20]), rand(rng, [2, 12]), rng.randint(4, 6)
        terms = [a + i * d for i in range(n)]
        shown = ", ".join(map(str, terms))
        return Draft(
            display_label=f"Find the next number: {shown}, ...",
            start=None,
            nodes=[
                node("s1", "numeric_value", str(d), ["s2"], step_type="difference"),
                node("s2", "numeric_value", str(terms[-1] + d), []),
            ],
            final={"expr": str(terms[-1] + d)},
        )
    if family in ("squares", "triangular"):
        k = rng.randint(4, 7)
        seq = [i * i if family == "squares" else i * (i + 1) // 2 for i in range(1, k + 1)]
        nxt = (k + 1) ** 2 if family == "squares" else (k + 1) * (k + 2) // 2
        shown = ", ".join(map(str, seq))
        return Draft(
            display_label=f"Find the next number: {shown}, ...",
            start=None,
            nodes=[node("s1", "numeric_value", str(nxt), [])],
            final={"expr": str(nxt)},
        )
    n = rng.randint(4, 12)
    odds = " + ".join(str(2 * i + 1) for i in range(n))
    return Draft(
        display_label=f"Find {odds}",
        start=odds,
        nodes=[node("s1", "expression", str(n * n), [], ["number"])],
        final={"expr": str(n * n)},
    )
