import pytest

from studyhelp.calibration.consistency import sample_with_consistency


async def test_primary_answer_is_the_temperature_zero_one() -> None:
    calls: list[float] = []

    async def call(temperature: float) -> str:
        calls.append(temperature)
        return "greedy" if temperature == 0.0 else "sampled"

    result = await sample_with_consistency(
        call, primary_request=0.0, sample_request=0.7, samples=3, answer_key=lambda r: r, stage="t"
    )
    assert result.primary == "greedy"
    assert sorted(calls) == [0.0, 0.7, 0.7]
    # Both samples disagreed with the primary.
    assert (result.agreeing, result.returned) == (1, 3)
    assert result.key == "1/3"


async def test_agreement_counts_samples_matching_the_primary() -> None:
    answers = iter(["a", "a", "b"])

    async def call(_request: int) -> str:
        return next(answers)

    result = await sample_with_consistency(
        call, primary_request=0, sample_request=1, samples=3, answer_key=lambda r: r, stage="t"
    )
    assert result.agreement == pytest.approx(2 / 3)


async def test_failed_extra_samples_leave_the_denominator() -> None:
    async def call(request: int) -> str:
        if request == 1:
            raise RuntimeError("rate limited")
        return "a"

    result = await sample_with_consistency(
        call, primary_request=0, sample_request=1, samples=3, answer_key=lambda r: r, stage="t"
    )
    assert (result.agreeing, result.returned) == (1, 1)


async def test_primary_failure_propagates() -> None:
    async def call(request: int) -> str:
        if request == 0:
            raise RuntimeError("down")
        return "a"

    with pytest.raises(RuntimeError, match="down"):
        await sample_with_consistency(
            call, primary_request=0, sample_request=1, samples=3, answer_key=lambda r: r, stage="t"
        )


async def test_single_sample_disables_sampling() -> None:
    calls = 0

    async def call(_request: int) -> str:
        nonlocal calls
        calls += 1
        return "a"

    result = await sample_with_consistency(
        call, primary_request=0, sample_request=1, samples=1, answer_key=lambda r: r, stage="t"
    )
    assert calls == 1
    assert result.key == "1/1"
