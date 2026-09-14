import pytest

from studyhelp.dialogue.confidence import decide_confidence, generate_confidence


class TestDecideConfidence:
    def test_first_attempt_is_full_confidence(self) -> None:
        assert decide_confidence(repeat_count=1, turn_budget=4) == 1.0

    def test_falls_linearly_toward_the_turn_budget(self) -> None:
        assert decide_confidence(repeat_count=2, turn_budget=4) == pytest.approx(0.75)
        assert decide_confidence(repeat_count=3, turn_budget=4) == pytest.approx(0.5)
        assert decide_confidence(repeat_count=4, turn_budget=4) == pytest.approx(0.25)

    def test_never_goes_negative_past_the_budget(self) -> None:
        assert decide_confidence(repeat_count=10, turn_budget=4) == 0.0

    def test_zero_turn_budget_is_zero_confidence(self) -> None:
        assert decide_confidence(repeat_count=1, turn_budget=0) == 0.0


class TestGenerateConfidence:
    def test_no_regeneration_needed_is_full_confidence(self) -> None:
        assert generate_confidence(attempts_used=0, exhausted=False, max_attempts=2) == 1.0

    def test_each_regeneration_attempt_lowers_confidence(self) -> None:
        zero = generate_confidence(attempts_used=0, exhausted=False, max_attempts=2)
        one = generate_confidence(attempts_used=1, exhausted=False, max_attempts=2)
        two = generate_confidence(attempts_used=2, exhausted=False, max_attempts=2)
        assert zero > one > two > 0.0

    def test_exhausted_is_always_zero_regardless_of_attempts_used(self) -> None:
        assert generate_confidence(attempts_used=0, exhausted=True, max_attempts=2) == 0.0
        assert generate_confidence(attempts_used=3, exhausted=True, max_attempts=2) == 0.0

    def test_zero_max_attempts_binary(self) -> None:
        assert generate_confidence(attempts_used=0, exhausted=False, max_attempts=0) == 1.0
        assert generate_confidence(attempts_used=1, exhausted=False, max_attempts=0) == 0.0
