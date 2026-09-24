"""Standard calibration and discrimination metrics, implemented with numpy
only so they run in CI without extra dependencies.

References (full citations in docs/confidence_methodology.md):
- ECE / MCE / reliability diagram: Naeini, Cooper & Hauskrecht (2015);
  Guo, Pleiss, Sun & Weinberger (2017).
- Brier score: Brier (1950).
- AUROC as a confidence-ranking metric: Hendrycks & Gimpel (2017);
  Geifman & El-Yaniv (2017).
- Wilson score interval: Wilson (1927). Jeffreys interval and the
  recommendation of both over the Wald interval: Brown, Cai & DasGupta (2001).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

_Z_95 = 1.959963984540054


def _as_arrays(
    confidences: ArrayLike, correct: ArrayLike
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    conf = np.asarray(confidences, dtype=np.float64)
    corr = np.asarray(correct, dtype=np.float64)
    if conf.shape != corr.shape:
        raise ValueError(f"shape mismatch: {conf.shape} confidences vs {corr.shape} labels")
    if conf.size and (conf.min() < 0.0 or conf.max() > 1.0):
        raise ValueError("confidences must lie in [0, 1]")
    return conf, corr


@dataclass(frozen=True)
class ReliabilityBin:
    lower: float
    upper: float
    count: int
    mean_confidence: float
    accuracy: float


def reliability_bins(
    confidences: ArrayLike, correct: ArrayLike, n_bins: int = 10
) -> list[ReliabilityBin]:
    """Equal-width bins over [0, 1]; the last bin is closed on the right so a
    confidence of exactly 1.0 lands in it. Empty bins are omitted."""
    conf, corr = _as_arrays(confidences, correct)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    indices = np.clip(np.digitize(conf, edges[1:-1], right=True), 0, n_bins - 1)
    bins: list[ReliabilityBin] = []
    for b in range(n_bins):
        mask = indices == b
        count = int(mask.sum())
        if count == 0:
            continue
        bins.append(
            ReliabilityBin(
                lower=float(edges[b]),
                upper=float(edges[b + 1]),
                count=count,
                mean_confidence=float(conf[mask].mean()),
                accuracy=float(corr[mask].mean()),
            )
        )
    return bins


def expected_calibration_error(
    confidences: ArrayLike, correct: ArrayLike, n_bins: int = 10
) -> float:
    """ECE = sum over bins of (|bin| / N) * |accuracy(bin) - confidence(bin)|."""
    conf, _ = _as_arrays(confidences, correct)
    if conf.size == 0:
        return 0.0
    total = conf.size
    return float(
        sum(
            b.count / total * abs(b.accuracy - b.mean_confidence)
            for b in reliability_bins(confidences, correct, n_bins)
        )
    )


def maximum_calibration_error(
    confidences: ArrayLike, correct: ArrayLike, n_bins: int = 10
) -> float:
    bins = reliability_bins(confidences, correct, n_bins)
    return max((abs(b.accuracy - b.mean_confidence) for b in bins), default=0.0)


def brier_score(confidences: ArrayLike, correct: ArrayLike) -> float:
    conf, corr = _as_arrays(confidences, correct)
    if conf.size == 0:
        return 0.0
    return float(np.mean((conf - corr) ** 2))


def auroc(confidences: ArrayLike, correct: ArrayLike) -> float | None:
    """Probability that a randomly chosen correct output gets a higher
    confidence than a randomly chosen incorrect one (ties count half) — the
    Mann-Whitney U statistic normalised to [0, 1]. `None` when only one
    class is present, since the quantity is undefined there (reporting 0.5
    or 1.0 instead would be a made-up number)."""
    conf, corr = _as_arrays(confidences, correct)
    pos = conf[corr == 1.0]
    neg = conf[corr == 0.0]
    if pos.size == 0 or neg.size == 0:
        return None
    # Rank-based U statistic with average ranks for ties.
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    values = np.concatenate([pos, neg])[order]
    ranks = np.empty(values.size, dtype=np.float64)
    i = 0
    while i < values.size:
        j = i
        while j + 1 < values.size and values[j + 1] == values[i]:
            j += 1
        ranks[i : j + 1] = (i + j) / 2.0 + 1.0
        i = j + 1
    full_ranks = np.empty_like(ranks)
    full_ranks[order] = ranks
    rank_sum_pos = full_ranks[: pos.size].sum()
    u = rank_sum_pos - pos.size * (pos.size + 1) / 2.0
    return float(u / (pos.size * neg.size))


def wilson_interval(successes: int, n: int, z: float = _Z_95) -> tuple[float, float]:
    """Wilson (1927) score interval for a binomial proportion. Returns
    (0, 1) for n == 0 — no evidence means no constraint."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def jeffreys_posterior_mean(successes: int, n: int) -> float:
    """Posterior mean of a binomial proportion under the Jeffreys prior
    Beta(1/2, 1/2): (k + 1/2) / (n + 1). Used instead of the raw frequency
    k/n so a bin with 3/3 correct reports 0.875, not a certainty it hasn't
    earned (and a bin with 0 observations reports 0.5)."""
    return (successes + 0.5) / (n + 1.0)


def cohen_kappa(a: list[object], b: list[object]) -> float | None:
    """Cohen (1960) kappa between two raters' labels on the same items —
    used for LLM-judge vs human agreement. `None` when undefined (no items,
    or chance agreement is already 1)."""
    if len(a) != len(b):
        raise ValueError("raters must label the same items")
    n = len(a)
    if n == 0:
        return None
    observed = sum(1 for x, y in zip(a, b, strict=True) if x == y) / n
    labels = set(a) | set(b)
    expected = sum((a.count(lab) / n) * (b.count(lab) / n) for lab in labels)
    if expected >= 1.0:
        return None
    return (observed - expected) / (1.0 - expected)
