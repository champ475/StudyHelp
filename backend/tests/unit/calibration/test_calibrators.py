import pytest

from studyhelp.calibration.calibrators import (
    BinnedCalibrator,
    IsotonicCalibrator,
    PlattCalibrator,
)


class TestBinnedCalibrator:
    def test_each_key_reports_its_own_posterior_and_interval(self) -> None:
        cal = BinnedCalibrator.fit(
            ["a", "a", "a", "a", "b", "b"], [True, True, True, False, False, False]
        )
        a = cal.apply("a")
        assert a.probability == pytest.approx((3 + 0.5) / 5)
        assert a.n == 4
        assert a.ci_low is not None and a.ci_high is not None
        assert a.ci_low < a.probability < a.ci_high
        assert not a.fallback
        assert cal.apply("b").probability == pytest.approx(0.5 / 3, abs=1e-4)

    def test_unseen_key_falls_back_to_pooled_and_says_so(self) -> None:
        cal = BinnedCalibrator.fit(["a", "b"], [True, False])
        value = cal.apply("never_seen")
        assert value.fallback
        assert value.n == 2
        assert value.probability == pytest.approx(1.5 / 3)

    def test_round_trips_through_the_artifact_dict(self) -> None:
        cal = BinnedCalibrator.fit(["x", "y", "y"], [True, True, False])
        restored = BinnedCalibrator.from_dict(cal.to_dict())
        assert restored.apply("y") == cal.apply("y")


class TestIsotonicCalibrator:
    def test_output_is_monotone_in_the_raw_score(self) -> None:
        scores = [0.1, 0.2, 0.3, 0.35, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
        labels = [False, False, True, False, False, True, True, False, True, True]
        cal = IsotonicCalibrator.fit(scores, labels)
        probs = [cal.apply(s).probability for s in [0.0, 0.15, 0.3, 0.45, 0.65, 0.95, 1.0]]
        assert probs == sorted(probs)

    def test_violating_neighbours_are_pooled(self) -> None:
        # 0.3 correct, 0.4 wrong violates monotonicity -> pooled into one block.
        cal = IsotonicCalibrator.fit([0.1, 0.3, 0.4, 0.9], [False, True, False, True])
        assert cal.n == [1, 2, 1]
        assert cal.apply(0.35).n == 2

    def test_ties_form_a_single_block(self) -> None:
        cal = IsotonicCalibrator.fit([0.5, 0.5, 0.5], [True, False, True])
        assert cal.n == [3]

    def test_smallest_score_reaching_a_target(self) -> None:
        cal = IsotonicCalibrator.fit(
            [0.1, 0.2, 0.3, 0.6, 0.7, 0.8, 0.9], [False, False, False, True, True, True, True]
        )
        threshold = cal.smallest_score_reaching(0.8)
        assert threshold == pytest.approx(0.6)
        assert cal.smallest_score_reaching(0.999) is None

    def test_round_trips_through_the_artifact_dict(self) -> None:
        cal = IsotonicCalibrator.fit([0.2, 0.4, 0.6], [False, True, True])
        assert IsotonicCalibrator.from_dict(cal.to_dict()).apply(0.5) == cal.apply(0.5)


class TestPlattCalibrator:
    def test_learns_the_direction_of_a_predictive_feature(self) -> None:
        features = [[0.0]] * 20 + [[2.0]] * 20
        labels = [True] * 18 + [False] * 2 + [True] * 4 + [False] * 16
        cal = PlattCalibrator.fit(["attempts_used"], features, labels)
        assert cal.weights[0] < 0
        assert (
            cal.apply({"attempts_used": 0.0}).probability
            > cal.apply({"attempts_used": 2.0}).probability
        )

    def test_constant_labels_yield_the_base_rate_not_a_certainty(self) -> None:
        cal = PlattCalibrator.fit(["f"], [[0.0], [1.0], [2.0], [3.0]], [True, True, True, False])
        p = cal.apply({"f": 1.5}).probability
        assert 0.5 < p < 1.0

    def test_round_trips_through_the_artifact_dict(self) -> None:
        cal = PlattCalibrator.fit(
            ["a", "b"], [[0, 1], [1, 0], [1, 1], [0, 0]], [True, False, True, False]
        )
        restored = PlattCalibrator.from_dict(cal.to_dict())
        assert restored.apply({"a": 1, "b": 1}).probability == pytest.approx(
            cal.apply({"a": 1, "b": 1}).probability, abs=1e-4
        )
