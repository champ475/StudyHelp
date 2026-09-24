"""Evaluation of the LLM-touching stages — classify (LLM fallback), decide,
generate — on bug-injected and slip cases (ARCHITECTURE.md D86).

Every case goes through the real code: `sample_with_consistency` for the
classify call, and the real `handle_step_submission()` orchestrator (with
the real leakage/readability gates and RAG retrieval) for decide and
generate. Labels:

- classify_llm: the closed-set pick (or "none") equals the misconception
  that generated the case; the buggy-rule matcher is *held out* so every
  injected bug reaches the LLM. Cases whose true misconception isn't among
  the retrieved candidates are skipped (no correct pick exists).
- decide: the decision's `error_type` is consistent with how the case was
  built — an injected systematic bug must not be called `careless`; a
  random single-field slip must be.
- generate: the accepted message passes every item of the judge rubric.
"""

from __future__ import annotations

import asyncio
import random
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Literal

from studyhelp.calibration.consistency import sample_with_consistency
from studyhelp.classification.classifier import ClassificationResult
from studyhelp.classification.rule_matcher import match_buggy_rule
from studyhelp.config import get_settings
from studyhelp.dialogue.orchestrator import MAX_GATE_REGENERATION_ATTEMPTS, handle_step_submission
from studyhelp.dialogue.readability_gate import flesch_kincaid_grade
from studyhelp.dialogue.state import DialogueStateStore
from studyhelp.dialogue.timing_policy import InterventionPolicy
from studyhelp.evaluation.bug_injection import InjectedCase
from studyhelp.evaluation.judge import Judge
from studyhelp.evaluation.llm_infra import CachedLLMClient, DiskCache
from studyhelp.llm.client import ClassifyCandidate, ClassifyRequest, LLMClient
from studyhelp.logging import get_logger
from studyhelp.schemas.misconception import MisconceptionEntry
from studyhelp.schemas.step_schema import Problem
from studyhelp.schemas.verify import ErrorSignal, FieldDiscrepancy, VerifyResult

logger = get_logger(__name__)


@dataclass
class LLMCaseResult:
    case: InjectedCase
    # classify, rule matcher held out
    classify_source: Literal["llm", "novel"] | None = None
    classify_output: str | None = None
    classify_agreeing: int = 0
    classify_returned: int = 0
    classify_candidates: int = 0
    classify_correct: bool | None = None
    # runtime path actually fed to the orchestrator (rule first, then LLM)
    runtime_source: str | None = None
    runtime_misconception_id: str | None = None
    # decide
    decide_error_type: str | None = None
    decide_agreeing: int = 0
    decide_returned: int = 0
    decide_correct: bool | None = None
    # generate
    message: str | None = None
    attempts_used: int = 0
    exhausted: bool = False
    readability_grade: float | None = None
    textbook_grounded: bool = False
    rubric: dict[str, Any] = field(default_factory=dict)
    generate_correct: bool | None = None
    # textbook lookup, as the orchestrator ran it
    textbook_passage_id: str | None = None
    textbook_context: str | None = None
    textbook_cosine: float | None = None
    decision_strategy: str | None = None
    error: str | None = None


def candidates_by_step(
    misconceptions: list[MisconceptionEntry],
) -> dict[tuple[str, str], list[ClassifyCandidate]]:
    """Same retrieval as `misconception_repository.get_candidates`, from the
    seed fixtures instead of Postgres."""
    out: dict[tuple[str, str], list[ClassifyCandidate]] = defaultdict(list)
    for m in misconceptions:
        out[(m.topic, m.step_type)].append(
            ClassifyCandidate(misconception_id=m.id, typical_mindset=m.typical_mindset)
        )
    return dict(out)


def select_cases(
    cases: list[InjectedCase], *, per_bug: int, slips: int, seed: int
) -> list[InjectedCase]:
    """Stratified sample: up to `per_bug` cases per bug code, and `slips`
    slip cases spread round-robin across topics — deterministic for a seed."""
    rng = random.Random(seed)
    by_bug: dict[str, list[InjectedCase]] = defaultdict(list)
    slips_by_topic: dict[str, list[InjectedCase]] = defaultdict(list)
    for c in cases:
        if c.true_bug_code:
            by_bug[c.true_bug_code].append(c)
        else:
            slips_by_topic[c.topic].append(c)
    chosen: list[InjectedCase] = []
    for code in sorted(by_bug):
        pool = by_bug[code][:]
        rng.shuffle(pool)
        chosen.extend(pool[:per_bug])
    topic_pools = {t: rng.sample(v, len(v)) for t, v in sorted(slips_by_topic.items())}
    picked = 0
    while picked < slips and any(topic_pools.values()):
        for topic in sorted(topic_pools):
            if picked >= slips:
                break
            if topic_pools[topic]:
                chosen.append(topic_pools[topic].pop())
                picked += 1
    return chosen


def _nearest_step_result(case: InjectedCase) -> VerifyResult:
    discrepancies = [
        FieldDiscrepancy(field=k, expected=v, actual=case.student.get(k))
        for k, v in case.correct.items()
        if case.student.get(k) != v
    ]
    return VerifyResult(
        is_valid=False,
        matched_step_id=None,
        confidence=1.0,
        error_signal=ErrorSignal(
            kind="field_mismatch",
            discrepant_fields=discrepancies,
            nearest_matched_step_id=case.step_id,
        ),
    )


async def evaluate_case(
    case: InjectedCase,
    *,
    problem: Problem,
    tutor: LLMClient,
    judge: Judge | None,
    cache: DiskCache,
    semaphore: asyncio.Semaphore,
    candidates: dict[tuple[str, str], list[ClassifyCandidate]],
    misconceptions: dict[str, MisconceptionEntry],
) -> LLMCaseResult:
    import fakeredis

    settings = get_settings()
    result = LLMCaseResult(case=case)
    client = CachedLLMClient(tutor, cache=cache, namespace="tutor", semaphore=semaphore)
    step_candidates = candidates.get((case.topic, case.step_type), [])
    candidate_ids = {c.misconception_id for c in step_candidates}
    result.classify_candidates = len(step_candidates)

    # --- classify, rule matcher held out ----------------------------------
    llm_primary: ClassificationResult | None = None
    if case.true_misconception_id is None or case.true_misconception_id in candidate_ids:
        request = ClassifyRequest(
            topic=case.topic,
            step_type=case.step_type,
            correct_step=case.correct,
            student_step=case.student,
            candidates=step_candidates,
        )
        consistency = await sample_with_consistency(
            client.classify,
            primary_request=request,
            sample_request=request.model_copy(
                update={"sampling_temperature": settings.self_consistency_temperature}
            ),
            samples=settings.self_consistency_samples,
            answer_key=lambda r: (
                r.misconception_id if r.misconception_id in candidate_ids else None
            ),
            stage="classify_eval",
        )
        output = consistency.primary.misconception_id
        output = output if output in candidate_ids else None
        result.classify_output = output
        result.classify_source = "llm" if output is not None else "novel"
        result.classify_agreeing = consistency.agreeing
        result.classify_returned = consistency.returned
        result.classify_correct = output == case.true_misconception_id
        llm_primary = ClassificationResult(
            source=result.classify_source,
            misconception_id=output,
            bug_code=None,
            confidence="low",
            rationale=consistency.primary.rationale,
        )

    # --- runtime classification: rule first, LLM fallback (D4) -------------
    rule = match_buggy_rule(case.step_type, case.correct, case.student)
    runtime: ClassificationResult | None
    if rule is not None:
        entry = misconceptions.get(rule.buggy_rule_id)
        runtime = ClassificationResult(
            source="rule",
            misconception_id=rule.buggy_rule_id,
            bug_code=rule.bug_code,
            confidence="high",
            rationale=entry.typical_mindset if entry else None,
        )
    else:
        runtime = llm_primary
    result.runtime_source = runtime.source if runtime else None
    result.runtime_misconception_id = runtime.misconception_id if runtime else None

    # --- decide + generate through the real orchestrator -------------------
    store = DialogueStateStore(fakeredis.FakeAsyncRedis(decode_responses=True))
    turn = await handle_step_submission(
        state_store=store,
        llm_client=client,
        session_id=f"eval-{case.problem_id}-{case.step_id}",
        problem_id=case.problem_id,
        topic=case.topic,
        step_type=case.step_type,
        correct_fields=case.correct,
        student_fields=case.student,
        verify_result=_nearest_step_result(case),
        classification=runtime,
        timing_policy=InterventionPolicy.IMMEDIATE,
        problem_is_complete=False,
        given=problem.given,
    )
    primary_decides = [resp for req, resp in client.decide_log if req.sampling_temperature == 0.0]
    if primary_decides and turn.decide_confidence is not None:
        decision = primary_decides[0]
        agreeing, returned = turn.decide_confidence.signal.removeprefix("agreement=").split("/")
        result.decide_error_type = decision.error_type
        result.decision_strategy = decision.remediation_strategy
        result.decide_agreeing, result.decide_returned = int(agreeing), int(returned)
        systematic = case.true_bug_code is not None
        result.decide_correct = (decision.error_type != "careless") == systematic

    result.message = turn.message
    result.exhausted = bool(
        turn.generate_confidence is not None
        and turn.generate_confidence.signal == "gates_exhausted"
    )
    result.attempts_used = (
        MAX_GATE_REGENERATION_ATTEMPTS + 1 if result.exhausted else len(client.generate_log) - 1
    )
    if client.generate_log:
        last_request = client.generate_log[-1][0]
        result.textbook_context = last_request.textbook_context
        result.textbook_grounded = last_request.textbook_context is not None
    if turn.textbook_lookup_confidence is not None:
        result.textbook_cosine = turn.textbook_lookup_confidence.raw
    result.textbook_passage_id = turn.textbook_passage_id

    if turn.message is not None and not result.exhausted:
        result.readability_grade = flesch_kincaid_grade(turn.message)
        if judge is not None:
            entry = misconceptions.get(runtime.misconception_id or "") if runtime else None
            verdict = await judge.rubric(
                message=turn.message,
                correct_step=case.correct,
                student_step=case.student,
                topic=case.topic,
                step_type=case.step_type,
                diagnosis=entry.typical_mindset if entry else None,
            )
            result.rubric = verdict.model_dump()
            result.generate_correct = verdict.passes
    return result


async def evaluate_cases(
    cases: list[InjectedCase],
    *,
    problems: dict[str, Problem],
    tutor: LLMClient,
    judge: Judge | None,
    cache: DiskCache,
    concurrency: int,
    misconceptions: list[MisconceptionEntry],
) -> list[LLMCaseResult]:
    semaphore = asyncio.Semaphore(concurrency)
    candidates = candidates_by_step(misconceptions)
    by_id = {m.id: m for m in misconceptions}
    # Cases run a few at a time; each case's own LLM calls share `semaphore`.
    case_gate = asyncio.Semaphore(max(1, concurrency))
    done = 0

    async def run(case: InjectedCase) -> LLMCaseResult:
        nonlocal done
        async with case_gate:
            try:
                out = await evaluate_case(
                    case,
                    problem=problems[case.problem_id],
                    tutor=tutor,
                    judge=judge,
                    cache=cache,
                    semaphore=semaphore,
                    candidates=candidates,
                    misconceptions=by_id,
                )
            except Exception as exc:  # noqa: BLE001 - one bad case must not sink the run
                logger.exception("eval_case_failed", origin=case.origin, problem_id=case.problem_id)
                out = LLMCaseResult(case=case, error=f"{type(exc).__name__}: {exc}"[:300])
            done += 1
            if done % 10 == 0:
                logger.info("eval_progress", done=done, total=len(cases))
            return out

    return list(await asyncio.gather(*(run(c) for c in cases)))
