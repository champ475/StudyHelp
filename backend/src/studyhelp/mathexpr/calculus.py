"""Calculus notation in student lines (ARCHITECTURE.md D108): ∫ (indefinite
and definite), d/dx, lim and Σ arrive from the editor as structured
MathJSON and are held as *unevaluated* sympy objects (`Integral`,
`Derivative`, `Limit`, `Sum`) — so `∫₀¹ x² dx` stays "the integral" for
form checks (it is not yet the number 1/3) while equivalence can still
evaluate it.

Evaluating an arbitrary integral or limit can run for a very long time
(Risch, Gruntz). Every evaluation of an expression containing ∫, lim or Σ
therefore runs in a separate worker process with a hard time budget; on
timeout the worker is killed and the caller gets `CalculusTimeoutError`
(a `ValueError`), which every equivalence path already maps to
*undecided* — passed through, never called wrong (D2). Derivatives are
always cheap and evaluate in-process.
"""

from __future__ import annotations

import concurrent.futures
import threading
from typing import Any

import sympy

CALCULUS_TIMEOUT_SECONDS = 2.0
_HEAVY = (sympy.Integral, sympy.Limit, sympy.Sum)

_lock = threading.Lock()
_pool: concurrent.futures.ProcessPoolExecutor | None = None


class CalculusTimeoutError(ValueError):
    pass


def has_heavy_calculus(expr: Any) -> bool:
    return bool(getattr(expr, "has", None)) and expr.has(*_HEAVY)


def has_calculus(expr: Any) -> bool:
    return bool(getattr(expr, "has", None)) and expr.has(*_HEAVY, sympy.Derivative)


def _doit(expr: Any) -> Any:
    return expr.doit()


def _get_pool() -> concurrent.futures.ProcessPoolExecutor:
    global _pool
    if _pool is None:
        _pool = concurrent.futures.ProcessPoolExecutor(max_workers=1)
    return _pool


def _reset_pool() -> None:
    global _pool
    if _pool is not None:
        for process in list(getattr(_pool, "_processes", {}).values()):
            process.terminate()
        _pool.shutdown(wait=False, cancel_futures=True)
    _pool = None


def evaluate(expr: Any, timeout: float = CALCULUS_TIMEOUT_SECONDS) -> Any:
    """`expr.doit()`, bounded in time when ∫ / lim / Σ are involved."""
    if not has_heavy_calculus(expr):
        return expr.doit()
    with _lock:
        future = _get_pool().submit(_doit, expr)
        try:
            result = future.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            _reset_pool()
            raise CalculusTimeoutError("calculus evaluation timed out") from None
        except concurrent.futures.process.BrokenProcessPool:
            _reset_pool()
            raise CalculusTimeoutError("calculus worker failed") from None
    if result.has(*_HEAVY):
        # sympy couldn't do it (returned the integral/limit unevaluated).
        raise CalculusTimeoutError("calculus expression left unevaluated")
    return result


def claimed_value(lhs: Any, rhs: Any) -> Any | None:
    """For a line `∫₀¹ x² dx = 1/3` (a calculus object stated equal to a
    value), the value it claims — `rhs` — else None."""
    if has_calculus(lhs) and not has_calculus(rhs):
        return rhs
    return None
