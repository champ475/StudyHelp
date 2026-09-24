"""The three calibrators used across the pipeline, each serialisable to the
plain-JSON calibration artifact so runtime needs no fitting code and no
scikit-learn.

- `BinnedCalibrator` — histogram binning (Zadrozny & Elkan 2001) over a
  *discrete* raw signal (verifier tier, buggy-rule id, self-consistency
  agreement level). Each bin reports the Jeffreys posterior mean of its
  empirical accuracy plus a Wilson 95% interval. A key never seen in the
  evaluation set falls back to the pooled bin, flagged as such.
- `IsotonicCalibrator` — isotonic regression via pool-adjacent-violators
  (Zadrozny & Elkan 2002) over a *continuous*, rank-meaningful raw signal
  (retrieval cosine similarity). Monotone by construction: a higher cosine
  can never map to a lower relevance probability.
- `PlattCalibrator` — Platt (1999) logistic scaling over a small feature
  vector (the generate stage's gate features), fitted by L2-regularised
  Newton-Raphson.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from studyhelp.calibration.metrics import jeffreys_posterior_mean, wilson_interval

POOLED_KEY = "__pooled__"


@dataclass(frozen=True)
class CalibratedValue:
    probability: float
    n: int
    ci_low: float | None
    ci_high: float | None
    fallback: bool = False
    """True when the exact bin/key had no evaluation data and a pooled
    estimate was used instead."""


# ---------------------------------------------------------------------------
# Histogram binning over a discrete key
# ---------------------------------------------------------------------------


@dataclass
class BinnedCalibrator:
    counts: dict[str, tuple[int, int]] = field(default_factory=dict)
    """key -> (successes, n)."""

    @classmethod
    def fit(cls, keys: Sequence[str], correct: Sequence[bool]) -> BinnedCalibrator:
        if len(keys) != len(correct):
            raise ValueError("keys and labels must have equal length")
        counts: dict[str, list[int]] = {}
        for key, ok in zip(keys, correct, strict=True):
            bucket = counts.setdefault(key, [0, 0])
            bucket[0] += int(bool(ok))
            bucket[1] += 1
        return cls(counts={k: (v[0], v[1]) for k, v in counts.items()})

    def _pooled(self) -> tuple[int, int]:
        return (sum(k for k, _ in self.counts.values()), sum(n for _, n in self.counts.values()))

    def apply(self, key: str) -> CalibratedValue:
        if key in self.counts:
            k, n = self.counts[key]
            fallback = False
        else:
            k, n = self._pooled()
            fallback = True
        low, high = wilson_interval(k, n)
        return CalibratedValue(
            probability=round(jeffreys_posterior_mean(k, n), 4),
            n=n,
            ci_low=round(low, 4),
            ci_high=round(high, 4),
            fallback=fallback,
        )

    def to_dict(self) -> dict[str, Any]:
        bins = {}
        for key, (k, n) in sorted(self.counts.items()):
            low, high = wilson_interval(k, n)
            bins[key] = {
                "successes": k,
                "n": n,
                "posterior_mean": round(jeffreys_posterior_mean(k, n), 4),
                "ci95": [round(low, 4), round(high, 4)],
            }
        return {
            "type": "binned",
            "prior": "jeffreys_beta(0.5,0.5)",
            "interval": "wilson_95",
            "bins": bins,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BinnedCalibrator:
        return cls(counts={k: (int(v["successes"]), int(v["n"])) for k, v in data["bins"].items()})


# ---------------------------------------------------------------------------
# Precomputed table (posteriors fitted offline by a model richer than binning)
# ---------------------------------------------------------------------------


@dataclass
class TableCalibrator:
    """key -> precomputed probability + interval. Used where the offline
    estimate is not a plain bin frequency — the buggy-rule posterior, which
    combines measured sensitivity and false-fire rate under a stated prior
    (`scripts/run_calibration.py`). Must carry a `POOLED_KEY` entry for
    unseen keys."""

    entries: dict[str, dict[str, Any]]

    def apply(self, key: str) -> CalibratedValue:
        entry = self.entries.get(key)
        fallback = entry is None
        if entry is None:
            entry = self.entries[POOLED_KEY]
        ci = entry.get("ci95") or [None, None]
        return CalibratedValue(
            probability=float(entry["probability"]),
            n=int(entry["n"]),
            ci_low=ci[0],
            ci_high=ci[1],
            fallback=fallback,
        )

    def to_dict(self) -> dict[str, Any]:
        return {"type": "table", "entries": self.entries}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TableCalibrator:
        return cls(entries=dict(data["entries"]))


# ---------------------------------------------------------------------------
# Isotonic regression over a continuous score
# ---------------------------------------------------------------------------


@dataclass
class IsotonicCalibrator:
    x_min: list[float]
    x_max: list[float]
    successes: list[int]
    n: list[int]
    """One entry per monotone block from pool-adjacent-violators, in
    ascending x order. A block's probability is its Jeffreys posterior mean,
    so blocks stay monotone non-decreasing only up to that smoothing — the
    PAV block means themselves are strictly what's monotone."""

    @classmethod
    def fit(cls, scores: Sequence[float], correct: Sequence[bool]) -> IsotonicCalibrator:
        if len(scores) != len(correct):
            raise ValueError("scores and labels must have equal length")
        if not scores:
            return cls(x_min=[], x_max=[], successes=[], n=[])
        order = sorted(range(len(scores)), key=lambda i: scores[i])
        # Each block: [x_min, x_max, successes, n]
        blocks: list[list[float]] = []
        for i in order:
            blocks.append([scores[i], scores[i], float(bool(correct[i])), 1.0])
            # Merge equal-x points first so ties form one block.
            while len(blocks) >= 2 and blocks[-1][0] == blocks[-2][1]:
                _merge_last_two(blocks)
            while (
                len(blocks) >= 2 and blocks[-2][2] / blocks[-2][3] > blocks[-1][2] / blocks[-1][3]
            ):
                _merge_last_two(blocks)
        return cls(
            x_min=[b[0] for b in blocks],
            x_max=[b[1] for b in blocks],
            successes=[int(b[2]) for b in blocks],
            n=[int(b[3]) for b in blocks],
        )

    def apply(self, score: float) -> CalibratedValue:
        if not self.n:
            return CalibratedValue(probability=0.5, n=0, ci_low=0.0, ci_high=1.0, fallback=True)
        # Block whose [x_min, x_max] contains the score, else the nearest
        # block on the left (step-function interpolation — no invented
        # probabilities between observed blocks).
        idx = 0
        for i, lo in enumerate(self.x_min):
            if score >= lo:
                idx = i
        k, n = self.successes[idx], self.n[idx]
        low, high = wilson_interval(k, n)
        return CalibratedValue(
            probability=round(jeffreys_posterior_mean(k, n), 4),
            n=n,
            ci_low=round(low, 4),
            ci_high=round(high, 4),
        )

    def smallest_score_reaching(self, target: float) -> float | None:
        """Lowest threshold t (a block's lower edge) such that the precision
        of everything accepted at t — all evaluated points with score >= t,
        pooled, Jeffreys posterior mean — is >= `target`. That is what a
        retrieval threshold actually controls, and how the RAG acceptance
        threshold is chosen from data instead of by hand. Pooling the whole
        accepted region (rather than asking one PAV block to clear the
        target alone) also stops tiny singleton blocks from vetoing an
        otherwise well-supported threshold."""
        suffix_k = 0
        suffix_n = 0
        best: float | None = None
        for lo, k, n in reversed(list(zip(self.x_min, self.successes, self.n, strict=True))):
            suffix_k += k
            suffix_n += n
            if jeffreys_posterior_mean(suffix_k, suffix_n) >= target:
                best = lo
        return best

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "isotonic",
            "algorithm": "pool_adjacent_violators",
            "blocks": [
                {
                    "x_min": round(lo, 6),
                    "x_max": round(hi, 6),
                    "successes": k,
                    "n": n,
                    "posterior_mean": round(jeffreys_posterior_mean(k, n), 4),
                }
                for lo, hi, k, n in zip(self.x_min, self.x_max, self.successes, self.n, strict=True)
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IsotonicCalibrator:
        blocks = data["blocks"]
        return cls(
            x_min=[float(b["x_min"]) for b in blocks],
            x_max=[float(b["x_max"]) for b in blocks],
            successes=[int(b["successes"]) for b in blocks],
            n=[int(b["n"]) for b in blocks],
        )


def _merge_last_two(blocks: list[list[float]]) -> None:
    right = blocks.pop()
    left = blocks[-1]
    left[1] = right[1]
    left[2] += right[2]
    left[3] += right[3]


# ---------------------------------------------------------------------------
# Platt / logistic scaling over a feature vector
# ---------------------------------------------------------------------------


def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


@dataclass
class PlattCalibrator:
    feature_names: list[str]
    weights: list[float]
    bias: float
    n: int
    l2: float = 1.0

    @classmethod
    def fit(
        cls,
        feature_names: list[str],
        features: Sequence[Sequence[float]],
        correct: Sequence[bool],
        *,
        l2: float = 1.0,
        iterations: int = 50,
    ) -> PlattCalibrator:
        x = np.asarray(features, dtype=np.float64)
        y = np.asarray([float(bool(c)) for c in correct], dtype=np.float64)
        if x.ndim != 2 or x.shape[0] != y.shape[0] or x.shape[1] != len(feature_names):
            raise ValueError(
                "features must be an (n_samples, n_features) matrix matching feature_names"
            )
        n_samples = x.shape[0]
        design = np.hstack([x, np.ones((n_samples, 1))])
        theta = np.zeros(design.shape[1])
        # The intercept is not penalised.
        penalty = np.full(design.shape[1], l2)
        penalty[-1] = 0.0
        for _ in range(iterations):
            logits = design @ theta
            p = 1.0 / (1.0 + np.exp(-logits))
            gradient = design.T @ (p - y) + penalty * theta
            weights = p * (1.0 - p)
            hessian = (
                design.T @ (design * weights[:, None])
                + np.diag(penalty)
                + 1e-9 * np.eye(design.shape[1])
            )
            step = np.linalg.solve(hessian, gradient)
            theta -= step
            if float(np.max(np.abs(step))) < 1e-8:
                break
        return cls(
            feature_names=list(feature_names),
            weights=[float(w) for w in theta[:-1]],
            bias=float(theta[-1]),
            n=int(n_samples),
            l2=l2,
        )

    def apply(self, features: dict[str, float]) -> CalibratedValue:
        z = self.bias + sum(
            w * float(features[name])
            for name, w in zip(self.feature_names, self.weights, strict=True)
        )
        return CalibratedValue(
            probability=round(_sigmoid(z), 4), n=self.n, ci_low=None, ci_high=None
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "platt",
            "feature_names": self.feature_names,
            "weights": [round(w, 6) for w in self.weights],
            "bias": round(self.bias, 6),
            "n": self.n,
            "l2": self.l2,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PlattCalibrator:
        return cls(
            feature_names=list(data["feature_names"]),
            weights=[float(w) for w in data["weights"]],
            bias=float(data["bias"]),
            n=int(data["n"]),
            l2=float(data.get("l2", 1.0)),
        )
