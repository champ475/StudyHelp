"""Session bootstrap + the full per-step pipeline (verify -> classify ->
orchestrate), streamed via SSE.

Event stream shape, per request:
  - "verdict": structured verifier output (not child-facing prose — no
    gate applies to it, it's a correctness signal, not generated text).
  - "classification": structured diagnostic data (rule/LLM source,
    misconception id) for observability/research logging — also not
    child-facing prose. A real chat UI should not render this event as a
    tutor message; Phase 4's frontend doesn't.
  - "message_chunk": word-chunked pieces of the dialogue turn's message.
    This is the ONLY event carrying LLM-generated child-facing text, and
    it is only ever emitted *after* `handle_step_submission()` has already
    cleared the leakage filter and readability gate — never a speculative
    stream of an unvetted draft (technical_architecture.md §6).
  - "turn_complete": final structured summary of the dialogue turn, now
    including a `pipeline_confidence` field (ARCHITECTURE.md D85,
    superseding D84's original "research-log only, never streamed" scope
    for this dev/tester build) — the same per-stage scores already written
    to the `events` table, surfaced to the frontend's dev/tester confidence
    display. Still never a *separate* SSE event, and still absent from
    "message_chunk" — the child-facing text itself carries no confidence
    data embedded in it.

Dev-mode only — no real auth/consent flow yet (ARCHITECTURE.md D18).
Session creation here is a local identity picker for Phase 4, not
something to point at real students.
"""

import dataclasses
import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from studyhelp.calibration.artifact import artifact_version
from studyhelp.calibration.scoring import score_verify
from studyhelp.calibration.stage import StageConfidence
from studyhelp.classification.classifier import classify_error
from studyhelp.classification.malrules.context import build_engine_context
from studyhelp.config import get_settings
from studyhelp.db.base import get_session
from studyhelp.db.models import ExperimentCondition, SessionModel, User, UserRole
from studyhelp.db.redis import get_redis
from studyhelp.db.repositories.curriculum_repository import (
    get_session_grade,
    get_session_user_id,
    record_skill_attempt,
    skill_id_for,
)
from studyhelp.db.repositories.event_repository import log_event
from studyhelp.db.repositories.problem_repository import get_problem
from studyhelp.dialogue.orchestrator import handle_step_submission
from studyhelp.dialogue.state import DialogueStateStore
from studyhelp.dialogue.timing_policy import InterventionPolicy
from studyhelp.llm.client import build_llm_client
from studyhelp.logging import get_logger
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification.engine import protected_math_for_node, visible_numbers_for
from studyhelp.verification.interface import registry

router = APIRouter(prefix="/sessions", tags=["sessions"])
logger = get_logger(__name__)

_LLM_UNAVAILABLE_MESSAGE = (
    "I'm having a little trouble thinking right now. Please try this step again in a moment."
)


class CreateSessionRequest(BaseModel):
    display_name: str
    experiment_condition: ExperimentCondition | None = None
    grade: int | None = Field(default=None, ge=5, le=12)
    """The student's class (ARCHITECTURE.md D93): drives persona,
    readability and prompt band (D89)."""


class CreateSessionResponse(BaseModel):
    session_id: uuid.UUID
    user_id: uuid.UUID


@router.post("", response_model=CreateSessionResponse)
async def create_session(
    request: CreateSessionRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CreateSessionResponse:
    user = User(
        id=uuid.uuid4(),
        role=UserRole.STUDENT,
        display_name=request.display_name,
        grade=request.grade,
    )
    session.add(user)
    await session.flush()

    db_session = SessionModel(
        id=uuid.uuid4(),
        user_id=user.id,
        started_at=datetime.now(UTC),
        experiment_condition=request.experiment_condition,
    )
    session.add(db_session)
    await session.commit()

    return CreateSessionResponse(session_id=db_session.id, user_id=user.id)


class StepSubmissionRequest(BaseModel):
    problem_id: str
    accepted_step_ids: list[str] = Field(default_factory=list)
    student_step: StudentStep
    timing_policy: InterventionPolicy = InterventionPolicy.IMMEDIATE
    previous_line: dict[str, Any] | None = None
    """Engine problems (Classes 6–12, ARCHITECTURE.md D91): the fields of
    the student's last accepted line, so an unauthored line can be checked
    as a valid transform of it. Ignored by Class 5 verifiers."""


def _chunk_message(message: str, *, words_per_chunk: int = 3) -> list[str]:
    """Word-chunked "streaming" of an already-fully-vetted message. Once
    real Groq token streaming is wired (Phase 3 follow-up once a key
    exists), this becomes actual token streaming instead of post-hoc
    chunking of a complete string — the SSE event shape doesn't change."""
    words = message.split(" ")
    return [" ".join(words[i : i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)]


def _sse_format(event_name: str, data: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data)}\n\n"


async def _pipeline_events(
    session_id: str, request: StepSubmissionRequest, db: AsyncSession
) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    problem = await get_problem(db, request.problem_id)
    if problem is None:
        yield "error", {"detail": f"Unknown problem '{request.problem_id}'"}
        return

    try:
        verifier = registry.get(problem.ncert_ref.topic)
    except KeyError as exc:
        yield "error", {"detail": str(exc)}
        return

    # The class whose persona/readability/prompt band applies this turn
    # (ARCHITECTURE.md D89/D93): the student's enrolled grade when known
    # (a Class 9 student revising a Class 7 problem is still 14), else the
    # problem's own class. The MathJSON whitelist always follows the
    # problem's class (engine verifier, D91).
    enrolled_grade = await get_session_grade(db, uuid.UUID(session_id))
    student_class = enrolled_grade or problem.ncert_ref.ncert_class
    state = ProblemState(
        problem=problem,
        accepted_step_ids=request.accepted_step_ids,
        previous_line=request.previous_line,
    )
    verify_result = verifier.verify_step(state, request.student_step)

    session_uuid = uuid.UUID(session_id)
    await log_event(
        db,
        event_type="step_submitted",
        session_id=session_uuid,
        problem_id=problem.problem_id,
        payload={
            "student_step": request.student_step.model_dump(),
            "accepted_step_ids": request.accepted_step_ids,
        },
    )
    verdict_event = await log_event(
        db,
        event_type="verdict",
        session_id=session_uuid,
        problem_id=problem.problem_id,
        step_id=verify_result.matched_step_id,
        payload=verify_result.model_dump(mode="json"),
    )
    yield "verdict", verify_result.model_dump(mode="json")

    # Student model (D16/D93): one attempt per decisive verdict - a clean
    # accept at a milestone, or a reject. Passthroughs and unauthored
    # intermediate lines say nothing about mastery. Gated OFF by default:
    # DPDP Rule 10 / D18 (see `Settings.student_model_enabled`).
    if get_settings().student_model_enabled:
        decisive = (verify_result.is_valid and verify_result.matched_step_id is not None) or (
            not verify_result.is_valid
            and verify_result.error_signal is not None
            and verify_result.error_signal.kind == "field_mismatch"
        )
        user_id = await get_session_user_id(db, session_uuid) if decisive else None
        if user_id is not None:
            await record_skill_attempt(
                db,
                user_id=user_id,
                skill_id=skill_id_for(problem.ncert_ref.topic, problem.ncert_ref.ncert_class),
                correct=verify_result.is_valid,
            )

    # Structured-widget topics already send structured `fields`; free-text
    # topics (fractions) send `{"text": ...}` and the verifier separately
    # derives the structured shape downstream classification/dialogue code
    # needs (schemas/verify.py's `parsed_fields` docstring).
    structured_student_fields = verify_result.parsed_fields or request.student_step.fields

    classification = None
    correct_fields: dict[str, Any] = {}
    target_node = None
    error_signal = verify_result.error_signal

    # A low-confidence field mismatch still gets `is_valid=True` (the
    # REJECT_THRESHOLD false-negative bias, D2/D22) so the child is never
    # wrongly told a correct step is wrong. But that raw field-agreement
    # score is a different kind of confidence than a buggy-rule match: the
    # rule library is a set of exact, deterministic signatures, not a fuzzy
    # heuristic, so a case the threshold waved through still deserves a
    # shot at the rule matcher before being treated as silently accepted.
    is_passthrough_mismatch = (
        verify_result.is_valid
        and verify_result.matched_step_id is None
        and error_signal is not None
        and error_signal.kind == "field_mismatch"
    )

    try:
        if verify_result.is_valid and not is_passthrough_mismatch:
            if verify_result.matched_step_id is not None:
                target_node = problem.node(verify_result.matched_step_id)
                correct_fields = target_node.expected_state if target_node else {}
        else:
            nearest = error_signal.nearest_matched_step_id if error_signal else None
            target_node = problem.node(nearest) if nearest else None
            if target_node is not None:
                correct_fields = target_node.expected_state
                discrepant = (
                    [d.field for d in error_signal.discrepant_fields] if error_signal else []
                )
                classification = await classify_error(
                    db,
                    build_llm_client(),
                    topic=problem.ncert_ref.topic,
                    step_type=target_node.type,
                    correct_fields=correct_fields,
                    student_fields=structured_student_fields,
                    discrepant_fields=discrepant,
                    event_id=verdict_event.id,
                    student_class=student_class,
                    engine_context=build_engine_context(
                        state,
                        target_node,
                        structured_student_fields,
                        error_signal.note if error_signal else None,
                    ),
                )
                yield "classification", dataclasses.asdict(classification)

        # A confirmed buggy-rule match is high-confidence evidence of a
        # real, known error even when the verifier's fuzzy field-agreement
        # score alone stayed below REJECT_THRESHOLD — the false-negative
        # bias is meant for genuinely ambiguous deviations, not ones a
        # known bug signature just confirmed. Only the dialogue-facing
        # copy of the verdict is overridden; the raw "verdict" event
        # already streamed to the client above stays the verifier's
        # honest, unmodified signal.
        effective_verify_result = verify_result
        if (
            is_passthrough_mismatch
            and classification is not None
            and classification.source == "rule"
        ):
            effective_verify_result = verify_result.model_copy(update={"is_valid": False})

        problem_is_complete = bool(
            target_node is not None and not target_node.next and effective_verify_result.is_valid
        )
        step_type = target_node.type if target_node is not None else request.student_step.step_type

        # Engine problems (D90/D91): what the math-aware leakage filter must
        # protect comes from the milestone node itself; numbers the student
        # can already see are exempt outside a solved line. Both are empty
        # for every Class 5 node (no check spec), leaving v1 untouched.
        protected_math = protected_math_for_node(target_node)
        own_line = structured_student_fields.get("expr")
        visible_numbers = (
            visible_numbers_for(problem, *([own_line] if isinstance(own_line, str) else []))
            if protected_math
            else frozenset()
        )

        state_store = DialogueStateStore(get_redis())
        dialogue_result = await handle_step_submission(
            state_store=state_store,
            llm_client=build_llm_client(),
            session_id=session_id,
            problem_id=problem.problem_id,
            topic=problem.ncert_ref.topic,
            step_type=step_type,
            correct_fields=correct_fields,
            student_fields=structured_student_fields,
            verify_result=effective_verify_result,
            classification=classification,
            timing_policy=request.timing_policy,
            problem_is_complete=problem_is_complete,
            given=problem.given,
            student_class=student_class,
            protected_math=protected_math,
            visible_numbers=visible_numbers,
            visible_choices=(
                target_node.check.choices or []
                if target_node is not None and target_node.check is not None
                else []
            ),
        )
    except Exception:
        # The verifier's verdict already streamed and is durable regardless
        # of what happens next (D1: the LLM is never the arbiter of
        # correctness). But everything past this point touches the LLM
        # (classification fallback, decide/generate) and a provider outage
        # or model error must not crash the SSE connection out from under
        # the child mid-step (D14's graceful-fallback principle applies to
        # infra failures too, not just turn-budget exhaustion) — degrade to
        # a safe, generic message instead of leaking a stack trace or
        # silently dropping the connection.
        logger.exception(
            "step_pipeline_llm_stage_failed", session_id=session_id, problem_id=problem.problem_id
        )
        yield "message_chunk", {"text": _LLM_UNAVAILABLE_MESSAGE}
        yield (
            "turn_complete",
            {
                "dialogue_event": "no_action",
                "turn_count": 0,
                "expects_retry": False,
                "message": _LLM_UNAVAILABLE_MESSAGE,
                # Nothing downstream of the verifier ran (that's the whole
                # point of this fallback) -- every stage genuinely didn't
                # run, not "ran and scored 0" (same None-vs-0.0 distinction
                # as everywhere else, D84).
                "pipeline_confidence": {
                    "verify": score_verify(verify_result, student_class=student_class).score,
                    "classify": None,
                    "textbook_lookup": None,
                    "decide": None,
                    "generate": None,
                },
                "pipeline_confidence_detail": {
                    "verify": score_verify(verify_result, student_class=student_class).to_payload(),
                    "classify": None,
                    "textbook_lookup": None,
                    "decide": None,
                    "generate": None,
                },
                "diagram_hint": False,
                "diagram_hint_reveal_answer": None,
            },
        )
        await db.commit()
        return

    if dialogue_result.message is not None:
        for chunk in _chunk_message(dialogue_result.message):
            yield "message_chunk", {"text": chunk}

    # Pipeline-transparency instrumentation (ARCHITECTURE.md D84, D85, D86)
    # — one row per step submission. Every score is a calibrated estimate of
    # P(stage output correct) with its raw signal, method, sample size and
    # 95% interval alongside (D86), never LLM self-reported. Logged to the
    # DB as the durable research artifact AND surfaced in `turn_complete`
    # for this build's dev/tester UI (D85). `None` for a stage means it
    # didn't run this turn, not "ran and produced zero confidence" — a real
    # 0.0 (e.g. no textbook corpus, exhausted gates) stays distinguishable.
    stage_detail: dict[str, StageConfidence | None] = {
        "verify": score_verify(effective_verify_result, student_class=student_class),
        "classify": classification.stage_confidence if classification is not None else None,
        "textbook_lookup": dialogue_result.textbook_lookup_confidence,
        "decide": dialogue_result.decide_confidence,
        "generate": dialogue_result.generate_confidence,
    }
    pipeline_confidence = {
        stage: (value.score if value is not None else None) for stage, value in stage_detail.items()
    }
    pipeline_confidence_detail = {
        stage: (value.to_payload() if value is not None else None)
        for stage, value in stage_detail.items()
    }
    await log_event(
        db,
        event_type="pipeline_confidence",
        session_id=session_uuid,
        problem_id=problem.problem_id,
        step_id=effective_verify_result.matched_step_id,
        payload={
            "schema": "stage_confidence.v2",
            "calibration_version": artifact_version(),
            "scores": pipeline_confidence,
            "detail": pipeline_confidence_detail,
            "textbook_passage_id": dialogue_result.textbook_passage_id,
        },
    )

    yield (
        "turn_complete",
        {
            "dialogue_event": dialogue_result.event,
            "turn_count": dialogue_result.turn_count,
            "expects_retry": dialogue_result.expects_retry,
            "message": dialogue_result.message,
            "pipeline_confidence": pipeline_confidence,
            "pipeline_confidence_detail": pipeline_confidence_detail,
            "diagram_hint": dialogue_result.diagram_hint,
            "diagram_hint_reveal_answer": dialogue_result.diagram_hint_reveal_answer,
        },
    )

    await db.commit()


@router.post("/{session_id}/steps")
async def submit_step(
    session_id: str,
    request: StepSubmissionRequest,
    db: Annotated[AsyncSession, Depends(get_session)],
) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        async for event_name, data in _pipeline_events(session_id, request, db):
            yield _sse_format(event_name, data)

    return StreamingResponse(stream(), media_type="text/event-stream")
