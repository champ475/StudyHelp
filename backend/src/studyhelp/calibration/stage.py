"""`StageConfidence` — the one value every pipeline stage reports.

`score` is what the UI chip and the `pipeline_confidence` log row show. It is
the calibrated probability when a calibrator exists for the stage, otherwise
the raw signal with `calibrated=False`. The remaining fields make that
number auditable: which raw signal produced it, which method mapped it, how
many labeled examples back it, and the 95% interval around it.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class StageConfidence:
    score: float
    raw: float
    signal: str
    """The raw signal's discrete key or description, e.g.
    `"tier=exact_frontier"`, `"rule=B1-smaller-from-larger"`,
    `"agreement=2/3"`, `"cosine=0.6123"`."""
    method: str
    """How `score` was obtained, e.g. `"binned(jeffreys)"`, `"isotonic(pav)"`,
    `"platt"`, or `"raw(uncalibrated)"`."""
    calibrated: bool
    n: int | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    fallback: bool = False
    """True when the calibrator had no data for this exact key and a pooled
    estimate was used."""

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


def uncalibrated(raw: float, signal: str) -> StageConfidence:
    value = round(max(0.0, min(1.0, raw)), 4)
    return StageConfidence(
        score=value, raw=value, signal=signal, method="raw(uncalibrated)", calibrated=False
    )
