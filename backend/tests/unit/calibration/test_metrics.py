import pytest

from studyhelp.calibration.metrics import (
    auroc,
    brier_score,
    expected_calibration_error,
    jeffreys_posterior_mean,
    maximum_calibration_error,
    reliability_bins,
    wilson_interval,
)


class TestExpectedCalibrationError:
    def test_perfectly_calibrated_bins_score_zero(self) -> None:
        # 0.8-confidence bin with 4/5 correct, 0.2-confidence bin with 1/5.
        conf = [0.8] * 5 + [0.2] * 5
        correct = [1, 1, 1, 1, 0] + [1, 0, 0, 0, 0]
        assert expected_calibration_error(conf, correct) == pytest.approx(0.0)

    def test_overconfidence_is_measured_as_the_weighted_gap(self) -> None:
        # Everything claims 0.9, only half is right -> gap 0.4 over all samples.
        conf = [0.9] * 10
        correct = [1] * 5 + [0] * 5
        assert expected_calibration_error(conf, correct) == pytest.approx(0.4)
        assert maximum_calibration_error(conf, correct) == pytest.approx(0.4)

    def test_confidence_of_exactly_one_lands_in_the_last_bin(self) -> None:
        bins = reliability_bins([1.0, 0.0], [1, 0], n_bins=10)
        assert [(b.lower, b.upper) for b in bins] == [(0.0, 0.1), (0.9, 1.0)]

    def test_rejects_out_of_range_confidences(self) -> None:
        with pytest.raises(ValueError):
            expected_calibration_error([1.2], [1])


def test_brier_score_known_value() -> None:
    assert brier_score([1.0, 0.0, 0.5], [1, 1, 0]) == pytest.approx((0 + 1 + 0.25) / 3)


class TestAuroc:
    def test_perfect_ranking(self) -> None:
        assert auroc([0.9, 0.8, 0.2, 0.1], [1, 1, 0, 0]) == pytest.approx(1.0)

    def test_inverted_ranking(self) -> None:
        assert auroc([0.1, 0.2, 0.8, 0.9], [1, 1, 0, 0]) == pytest.approx(0.0)

    def test_ties_count_half(self) -> None:
        assert auroc([0.5, 0.5], [1, 0]) == pytest.approx(0.5)

    def test_undefined_with_a_single_class(self) -> None:
        assert auroc([0.9, 0.8], [1, 1]) is None


class TestBinomialEstimates:
    def test_wilson_interval_matches_reference_value(self) -> None:
        # Reference: 8/10 -> Wilson 95% interval (0.4902, 0.9433).
        low, high = wilson_interval(8, 10)
        assert low == pytest.approx(0.4902, abs=1e-4)
        assert high == pytest.approx(0.9433, abs=1e-4)

    def test_wilson_with_no_data_is_uninformative(self) -> None:
        assert wilson_interval(0, 0) == (0.0, 1.0)

    def test_jeffreys_mean_never_claims_certainty_from_few_samples(self) -> None:
        assert jeffreys_posterior_mean(3, 3) == pytest.approx(0.875)
        assert jeffreys_posterior_mean(0, 0) == pytest.approx(0.5)
        assert jeffreys_posterior_mean(0, 3) == pytest.approx(0.125)
