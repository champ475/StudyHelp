"""The orchestrator threads the student's class into every LLM request
and gates readability at that class's ceiling (ARCHITECTURE.md D89)."""

import fakeredis
import pytest

from studyhelp.dialogue.orchestrator import handle_step_submission
from studyhelp.dialogue.state import DialogueStateStore
from studyhelp.dialogue.timing_policy import InterventionPolicy
from studyhelp.llm.client import (
    ClassifyRequest,
    ClassifyResponse,
    DecideRequest,
    DecideResponse,
    GenerateRequest,
    GenerateResponse,
)
from studyhelp.schemas.verify import ErrorSignal, VerifyResult

_INVALID = VerifyResult(
    is_valid=False,
    matched_step_id=None,
    confidence=1.0,
    error_signal=ErrorSignal(kind="field_mismatch", nearest_matched_step_id="s2"),
)

# Flesch-Kincaid ~8.6 raw: too hard for Class 5 or 6, fine for Class 9+.
_MEDIUM_MESSAGE = (
    "Think carefully about what happens to both sides of the equation when you subtract "
    "the same quantity. Which quantity would isolate the unknown on the left-hand side?"
)


class _Recorder:
    def __init__(self, message: str) -> None:
        self.message = message
        self.decide_requests: list[DecideRequest] = []
        self.generate_requests: list[GenerateRequest] = []

    async def classify(self, request: ClassifyRequest) -> ClassifyResponse:
        return ClassifyResponse(misconception_id=None, rationale="n/a")

    async def decide(self, request: DecideRequest) -> DecideResponse:
        self.decide_requests.append(request)
        return DecideResponse(
            error_type="procedural", remediation_strategy="x", instructional_intent="y"
        )

    async def generate(self, request: GenerateRequest) -> GenerateResponse:
        self.generate_requests.append(request)
        return GenerateResponse(
            message=self.message, expects_retry=True, hint_level=1, concept_flag=None
        )


async def _run(recorder: _Recorder, student_class: int) -> str | None:
    result = await handle_step_submission(
        state_store=DialogueStateStore(fakeredis.FakeAsyncRedis(decode_responses=True)),
        llm_client=recorder,  # type: ignore[arg-type]
        session_id="s1",
        problem_id="p1",
        topic="c09.linear_equations",
        step_type="equation_line",
        correct_fields={"expr": "2x = 4"},
        student_fields={"expr": "2x = 10"},
        verify_result=_INVALID,
        classification=None,
        timing_policy=InterventionPolicy.IMMEDIATE,
        problem_is_complete=False,
        student_class=student_class,
    )
    return result.message


@pytest.mark.parametrize("student_class", [5, 9, 12])
async def test_student_class_reaches_decide_and_generate(student_class: int) -> None:
    recorder = _Recorder("Look again at that line. What did you do to each side?")
    await _run(recorder, student_class)
    assert recorder.decide_requests
    assert recorder.generate_requests
    assert {r.student_class for r in recorder.decide_requests} == {student_class}
    assert {r.student_class for r in recorder.generate_requests} == {student_class}


async def test_same_message_rejected_for_class_6_but_accepted_for_class_10() -> None:
    low = _Recorder(_MEDIUM_MESSAGE)
    high = _Recorder(_MEDIUM_MESSAGE)
    assert await _run(low, 6) != _MEDIUM_MESSAGE  # fell back after the gate rejected it
    assert await _run(high, 10) == _MEDIUM_MESSAGE
    feedback = [r.regeneration_feedback for r in low.generate_requests if r.regeneration_feedback]
    assert feedback and "an 11-year-old" in feedback[0]
