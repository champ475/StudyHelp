import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from studyhelp import config
from studyhelp.calibration import artifact
from studyhelp.calibration.calibrators import BinnedCalibrator, IsotonicCalibrator, PlattCalibrator
from studyhelp.calibration.scoring import (
    score_classify_llm,
    score_classify_rule,
    score_decide,
    score_generate,
    score_textbook_lookup,
    score_verify,
    verify_tier,
)
from studyhelp.schemas.verify import ErrorSignal, VerifyResult


@pytest.fixture
def use_artifact(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    """Points the runtime loader at a temp artifact; the test writes it."""
    path = tmp_path / "calibration.json"
    monkeypatch.setenv("CALIBRATION_ARTIFACT_PATH", str(path))
    config.get_settings.cache_clear()
    artifact.load_artifact.cache_clear()
    yield path
    config.get_settings.cache_clear()
    artifact.load_artifact.cache_clear()


def _write(path: Path, stages: dict[str, object], rag: dict[str, object] | None = None) -> None:
    payload: dict[str, object] = {
        "schema_version": artifact.SCHEMA_VERSION,
        "generated_at": "2026-09-24T00:00:00Z",
        "stages": {name: {"calibrator": cal} for name, cal in stages.items()},
    }
    if rag is not None:
        payload["rag"] = rag
    path.write_text(json.dumps(payload), encoding="utf-8")
    artifact.load_artifact.cache_clear()


_REJECT = VerifyResult(
    is_valid=False,
    matched_step_id=None,
    confidence=1.0,
    field_agreement=0.5,
    error_signal=ErrorSignal(kind="field_mismatch", nearest_matched_step_id="s1"),
)


class TestVerifyTier:
    @pytest.mark.parametrize(
        ("result", "tier"),
        [
            (VerifyResult(is_valid=True, matched_step_id="s1", confidence=1.0), "exact_frontier"),
            (
                VerifyResult(
                    is_valid=True,
                    matched_step_id="s3",
                    confidence=0.85,
                    error_signal=ErrorSignal(kind="none", note="non_adjacent_valid_match"),
                ),
                "exact_non_adjacent",
            ),
            (_REJECT, "reject_field_mismatch"),
            (
                VerifyResult(
                    is_valid=True,
                    matched_step_id=None,
                    confidence=0.5,
                    error_signal=ErrorSignal(
                        kind="field_mismatch", note="low_confidence_passthrough"
                    ),
                ),
                "passthrough_low_agreement",
            ),
            (
                VerifyResult(
                    is_valid=False,
                    matched_step_id=None,
                    confidence=1.0,
                    error_signal=ErrorSignal(kind="malformed"),
                ),
                "reject_malformed",
            ),
        ],
    )
    def test_maps_each_verifier_output_shape(self, result: VerifyResult, tier: str) -> None:
        assert verify_tier(result) == tier


class TestWithoutArtifact:
    def test_every_stage_reports_raw_and_says_it_is_uncalibrated(self, use_artifact: Path) -> None:
        for conf in [
            score_verify(_REJECT),
            score_classify_rule("B1"),
            score_classify_llm(source="llm", agreeing=2, returned=3),
            score_textbook_lookup(0.42),
            score_decide(agreeing=3, returned=3),
            score_generate(
                attempts_used=1,
                exhausted=False,
                max_attempts=2,
                readability_grade=3.0,
                max_grade=5.0,
                textbook_grounded=True,
            ),
        ]:
            assert conf.calibrated is False
            assert conf.method == "raw(uncalibrated)"
            assert conf.score == conf.raw

    def test_rag_threshold_falls_back_to_configured_value(
        self, use_artifact: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert artifact.rag_threshold() == config.get_settings().rag_confidence_threshold


class TestWithArtifact:
    def test_binned_stages_use_their_fitted_bins(self, use_artifact: Path) -> None:
        verify_cal = BinnedCalibrator.fit(
            ["tier=reject_field_mismatch"] * 10, [True] * 9 + [False]
        ).to_dict()
        _write(use_artifact, {"verify": verify_cal})
        conf = score_verify(_REJECT)
        assert conf.calibrated
        assert conf.score == pytest.approx(9.5 / 11, abs=1e-4)
        assert conf.n == 10
        assert conf.raw == 1.0
        assert conf.ci_low is not None and conf.ci_low < conf.score

    def test_isotonic_stage(self, use_artifact: Path) -> None:
        cal = IsotonicCalibrator.fit([0.2, 0.3, 0.6, 0.7], [False, False, True, True]).to_dict()
        _write(use_artifact, {"textbook_lookup": cal})
        low = score_textbook_lookup(0.25)
        high = score_textbook_lookup(0.65)
        assert low.calibrated and high.calibrated
        assert high.score > low.score

    def test_platt_stage(self, use_artifact: Path) -> None:
        cal = PlattCalibrator.fit(
            ["attempts_used", "readability_margin", "textbook_grounded"],
            [[0, 2, 1], [0, 1, 0], [2, 0, 0], [1, 0, 1]],
            [True, True, False, False],
        ).to_dict()
        _write(use_artifact, {"generate": cal})
        conf = score_generate(
            attempts_used=0,
            exhausted=False,
            max_attempts=2,
            readability_grade=3.0,
            max_grade=5.0,
            textbook_grounded=True,
        )
        assert conf.calibrated
        assert conf.method == "platt"

    def test_exhausted_generate_is_zero_even_when_calibrated(self, use_artifact: Path) -> None:
        conf = score_generate(
            attempts_used=3,
            exhausted=True,
            max_attempts=2,
            readability_grade=None,
            max_grade=5.0,
            textbook_grounded=False,
        )
        assert conf.score == 0.0
        assert conf.calibrated is False

    def test_rag_threshold_precedence(
        self, use_artifact: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _write(use_artifact, {}, rag={"threshold": {"value": 0.41}})
        assert artifact.rag_threshold() == pytest.approx(0.41)
        monkeypatch.setenv("RAG_CONFIDENCE_THRESHOLD_OVERRIDE", "0.55")
        config.get_settings.cache_clear()
        assert artifact.rag_threshold() == pytest.approx(0.55)

    def test_schema_mismatch_is_ignored_not_trusted(self, use_artifact: Path) -> None:
        use_artifact.write_text(json.dumps({"schema_version": 999, "stages": {}}), encoding="utf-8")
        artifact.load_artifact.cache_clear()
        assert artifact.load_artifact() is None


class TestEngineBands:
    """Classes 6–12 (D109): their own calibrators, keyed by grade band ×
    tier with the tier pooled over bands as the fallback key."""

    def test_band_key_then_pooled_tier(self, use_artifact: Path) -> None:
        cal = BinnedCalibrator.fit(
            ["band=middle|tier=reject_field_mismatch"] * 10 + ["tier=reject_field_mismatch"] * 10,
            [True] * 10 + [True] * 9 + [False],
        )
        _write(use_artifact, {"verify_engine": cal.to_dict()})
        middle = score_verify(_REJECT, student_class=7)
        assert middle.calibrated and middle.signal == "band=middle|tier=reject_field_mismatch"
        senior = score_verify(_REJECT, student_class=12)
        assert senior.calibrated and senior.signal == "tier=reject_field_mismatch"
        assert not senior.fallback

    def test_class_5_never_uses_the_engine_calibrator(self, use_artifact: Path) -> None:
        cal = BinnedCalibrator.fit(["tier=reject_field_mismatch"], [True])
        _write(use_artifact, {"verify_engine": cal.to_dict()})
        assert score_verify(_REJECT, student_class=5).calibrated is False

    def test_malrule_posterior_from_its_own_table(self, use_artifact: Path) -> None:
        table = {
            "type": "table",
            "entries": {
                "rule=ALG1-transpose-no-sign-change": {
                    "probability": 0.99,
                    "ci95": [0.98, 1.0],
                    "n": 900,
                },
                "__pooled__": {"probability": 0.97, "ci95": [0.95, 0.99], "n": 5000},
            },
        }
        _write(use_artifact, {"classify_malrule": table})
        conf = score_classify_rule("ALG1-transpose-no-sign-change", student_class=8)
        assert conf.calibrated and conf.score == 0.99
