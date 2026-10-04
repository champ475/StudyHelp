"""Hard size limits on any math value built from untrusted input.

A student's MathJSON (or an LLM draft's math span) is untrusted. Without
caps, `9^9^9^9` or a 10,000-node expression turns one step submission into
a CPU-exhaustion request against the verifier, which evaluates candidates
numerically and symbolically. Every parser in this package calls
`check_limits()` on what it builds and fails closed (`MathInputTooLargeError`,
a `ValueError`, reported as a malformed step) rather than evaluating it.
"""

from __future__ import annotations

from typing import Any

import sympy

MAX_NODES = 400
MAX_ABS_INTEGER = 10**30
MAX_ABS_EXPONENT = 200
MAX_FACTORIAL_ARG = 200
MAX_SOURCE_CHARS = 2000


class MathInputTooLargeError(ValueError):
    pass


def check_limits(expr: Any) -> None:
    nodes = 0
    for node in sympy.preorder_traversal(expr):
        nodes += 1
        if nodes > MAX_NODES:
            raise MathInputTooLargeError(f"expression has more than {MAX_NODES} nodes")
        if isinstance(node, sympy.Integer) and abs(int(node)) > MAX_ABS_INTEGER:
            raise MathInputTooLargeError("integer literal too large")
        if isinstance(node, sympy.Pow):
            exponent = node.exp
            if exponent.is_number:
                try:
                    magnitude = abs(float(exponent))
                except (TypeError, ValueError):
                    continue
                if magnitude > MAX_ABS_EXPONENT:
                    raise MathInputTooLargeError("exponent too large")
            # A tower like 9^(9^9): even a modest inner exponent explodes
            # once it's itself a power — reject nested numeric powers in
            # the exponent outright.
            if isinstance(exponent, sympy.Pow) and exponent.is_number:
                raise MathInputTooLargeError("nested power in exponent")
        if isinstance(node, sympy.binomial):
            top = node.args[0]
            if top.is_number and abs(float(top)) > MAX_FACTORIAL_ARG:
                raise MathInputTooLargeError("binomial argument too large")
        if isinstance(node, sympy.factorial):
            arg = node.args[0]
            if arg.is_number and abs(float(arg)) > MAX_FACTORIAL_ARG:
                raise MathInputTooLargeError("factorial argument too large")
