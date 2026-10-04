"""Runtime loader for the committed calibration artifact and the three
`calibrate_*` entry points the pipeline calls.

The artifact (`seed/fixtures/calibration/calibration.json`) is written only
by `scripts/run_calibration.py`, reviewed, and committed — same posture as
the golden regression cases. It never contains textbook text (D83): RAG
entries are keyed by passage id only.

A missing artifact, or a stage missing from it, is not an error: the stage
reports its raw signal with `calibrated=False`. That keeps a fresh clone
(and CI) working, and keeps "we have not measured this yet" visible in the
logged data instead of being papered over.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from studyhelp.calibration.calibrators import (
    BinnedCalibrator,
    CalibratedValue,
    IsotonicCalibrator,
    PlattCalibrator,
    TableCalibrator,
)
from studyhelp.calibration.stage import StageConfidence, uncalibrated
from studyhelp.config import get_settings
from studyhelp.logging import get_logger

logger = get_logger(__name__)

SCHEMA_VERSION = 1


def _backend_root() -> Path:
    # calibration/artifact.py -> studyhelp -> src -> backend
    return Path(__file__).resolve().parents[3]


def artifact_path() -> Path:
    configured = Path(get_settings().calibration_artifact_path)
    return configured if configured.is_absolute() else _backend_root() / configured


@lru_cache
def load_artifact() -> dict[str, Any] | None:
    path = artifact_path()
    try:
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.info("calibration_artifact_missing", path=str(path))
        return None
    if data.get("schema_version") != SCHEMA_VERSION:
        logger.warning(
            "calibration_artifact_schema_mismatch",
            path=str(path),
            found=data.get("schema_version"),
            expected=SCHEMA_VERSION,
        )
        return None
    return data


def artifact_version() -> str | None:
    data = load_artifact()
    return None if data is None else str(data.get("generated_at"))


def _stage_calibrator(stage: str) -> dict[str, Any] | None:
    data = load_artifact()
    if data is None:
        return None
    entry = data.get("stages", {}).get(stage)
    if not entry or "calibrator" not in entry:
        return None
    calibrator: dict[str, Any] = entry["calibrator"]
    return calibrator


def _from_value(value: CalibratedValue, *, raw: float, signal: str, method: str) -> StageConfidence:
    return StageConfidence(
        score=value.probability,
        raw=round(raw, 4),
        signal=signal,
        method=method,
        calibrated=True,
        n=value.n,
        ci_low=value.ci_low,
        ci_high=value.ci_high,
        fallback=value.fallback,
    )


def calibrate_binned(stage: str, *, key: str, raw: float) -> StageConfidence:
    signal = key
    spec = _stage_calibrator(stage)
    if spec is not None and spec.get("type") == "table":
        value = TableCalibrator.from_dict(spec).apply(key)
        return _from_value(value, raw=raw, signal=signal, method=spec.get("method", "table"))
    if spec is None or spec.get("type") != "binned":
        return uncalibrated(raw, signal)
    value = BinnedCalibrator.from_dict(spec).apply(key)
    return _from_value(value, raw=raw, signal=signal, method="binned(jeffreys)")


def calibrate_binned_first(stage: str, *, keys: list[str], raw: float) -> StageConfidence:
    """Like `calibrate_binned`, trying `keys` in order and using the first
    the calibrator has data for — e.g. this grade band's tier, then the
    tier pooled over bands (D109) — before the stage-wide pooled estimate."""
    spec = _stage_calibrator(stage)
    if spec is not None and spec.get("type") == "binned":
        bins = spec.get("bins", {})
        for key in keys:
            if key in bins:
                return calibrate_binned(stage, key=key, raw=raw)
    return calibrate_binned(stage, key=keys[0], raw=raw)


def calibrate_isotonic(stage: str, *, raw: float) -> StageConfidence:
    signal = f"score={raw:.4f}"
    spec = _stage_calibrator(stage)
    if spec is None or spec.get("type") != "isotonic":
        return uncalibrated(raw, signal)
    value = IsotonicCalibrator.from_dict(spec).apply(raw)
    return _from_value(value, raw=raw, signal=signal, method="isotonic(pav)")


def calibrate_platt(stage: str, *, features: dict[str, float], raw: float) -> StageConfidence:
    signal = ",".join(f"{k}={v:g}" for k, v in sorted(features.items()))
    spec = _stage_calibrator(stage)
    if spec is None or spec.get("type") != "platt":
        return uncalibrated(raw, signal)
    calibrator = PlattCalibrator.from_dict(spec)
    if set(calibrator.feature_names) - set(features):
        logger.warning("calibration_platt_missing_features", stage=stage, have=sorted(features))
        return uncalibrated(raw, signal)
    return _from_value(calibrator.apply(features), raw=raw, signal=signal, method="platt")


def rag_threshold() -> float:
    """The retrieval acceptance threshold: the data-derived value from the
    artifact when present (lowest cosine whose calibrated relevance reaches
    the artifact's target precision), else the configured
    `RAG_CONFIDENCE_THRESHOLD` fallback. An explicit env override always
    wins, so an operator can still pin it."""
    settings = get_settings()
    if settings.rag_confidence_threshold_override is not None:
        return settings.rag_confidence_threshold_override
    data = load_artifact()
    if data is not None:
        value = data.get("rag", {}).get("threshold", {}).get("value")
        if isinstance(value, (int, float)):
            return float(value)
    return settings.rag_confidence_threshold
