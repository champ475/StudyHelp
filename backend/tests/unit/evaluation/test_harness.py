"""Pins the offline evaluation harness itself (ARCHITECTURE.md D86): if the
harness is wrong, every calibrated number built on it is wrong too."""

import asyncio
from pathlib import Path

import pytest

from studyhelp.evaluation.bug_injection import BUG_SPECS, inject_all
from studyhelp.evaluation.deterministic import (
    build_verify_cases,
    run_rule_cases,
    run_verify_cases,
)
from studyhelp.evaluation.llm_infra import CachedLLMClient, DiskCache
from studyhelp.evaluation.llm_stages import evaluate_cases, select_cases
from studyhelp.evaluation.rag_eval import JudgedHit, RetrievalQuery, ir_metrics
from studyhelp.evaluation.render import render
from studyhelp.llm.client import ClassifyRequest
from studyhelp.llm.providers.mock import MockLLMProvider
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.seed.loader import load_legacy_problems, load_misconceptions
from studyhelp.verification import registry

PROBLEMS = load_legacy_problems()

# Known verifier issue surfaced by this harness, flagged to the founder rather
# than silently fixed (ARCHITECTURE.md D86): a wrong `combined_result_digit`
# on subtraction-borrow-014's combined borrow step is accepted as a skip-ahead
# match against the plain borrow node, whose expected_state has no such field.
KNOWN_VERDICT_ERRORS = {
    ("subtraction-borrow-014", "tens 4->3, units 2->12, result 6"),
    ("subtraction-borrow-014", "tens 4->3, units 2->12, result 4"),
}


def test_renderer_is_the_inverse_of_every_topic_parser() -> None:
    """Every node's own correct step, rendered and submitted from the start
    of its path, must be accepted — otherwise the harness would be testing
    its own renderer instead of the verifier."""
    for problem in PROBLEMS:
        topic = problem.ncert_ref.topic
        accepted: list[str] = []
        node = problem.step_graph[0]
        while True:
            result = registry.get(topic).verify_step(
                ProblemState(problem=problem, accepted_step_ids=accepted),
                StudentStep(
                    step_type="free_text",
                    fields={"text": render(topic, node.type, dict(node.expected_state))},
                ),
            )
            assert result.is_valid, (problem.problem_id, node.step_id, result)
            accepted.append(node.step_id)
            if not node.next:
                break
            next_node = problem.node(node.next[0])
            assert next_node is not None
            node = next_node


def test_every_buggy_rule_has_injected_cases_that_differ_from_the_correct_step() -> None:
    cases = inject_all(PROBLEMS)
    for spec in BUG_SPECS:
        mine = [c for c in cases if c.true_bug_code == spec.bug_code]
        assert mine, f"no injections generated for {spec.bug_code}"
        assert all(c.student != c.correct for c in mine)


def test_slips_never_duplicate_a_bug_output_at_the_same_step() -> None:
    cases = inject_all(PROBLEMS)
    bug_outputs = {
        (c.problem_id, c.step_id, repr(sorted(c.student.items()))) for c in cases if c.true_bug_code
    }
    for c in cases:
        if c.true_bug_code is None:
            assert (c.problem_id, c.step_id, repr(sorted(c.student.items()))) not in bug_outputs


def test_verify_verdicts_are_only_wrong_where_expected() -> None:
    outcomes = run_verify_cases(PROBLEMS, build_verify_cases(PROBLEMS))
    unexpected = {
        (o.case.problem_id, o.case.text)
        for o in outcomes
        if not o.correct and o.tier != "tier=passthrough_low_agreement"
    }
    assert unexpected <= KNOWN_VERDICT_ERRORS
    # The D2 passthrough tier exists to let ambiguous deviations through
    # un-flagged; on this set every one of them was in fact wrong.
    passthrough = [o for o in outcomes if o.tier == "tier=passthrough_low_agreement"]
    assert passthrough and not any(o.correct for o in passthrough)


def test_each_rule_fires_on_its_own_injections() -> None:
    outcomes = run_rule_cases([c for c in inject_all(PROBLEMS) if c.true_bug_code])
    hit_codes = {o.fired_bug_code for o in outcomes if o.correct}
    assert {spec.bug_code for spec in BUG_SPECS} <= hit_codes


def test_select_cases_is_deterministic_and_stratified() -> None:
    cases = inject_all(PROBLEMS)
    a = select_cases(cases, per_bug=2, slips=10, seed=3)
    b = select_cases(cases, per_bug=2, slips=10, seed=3)
    assert a == b
    assert sum(1 for c in a if c.true_bug_code is None) == 10
    per_code: dict[str, int] = {}
    for c in a:
        if c.true_bug_code:
            per_code[c.true_bug_code] = per_code.get(c.true_bug_code, 0) + 1
    assert max(per_code.values()) <= 2


async def test_identical_sampling_requests_stay_independent_cache_entries(
    tmp_path: Path,
) -> None:
    """k identical self-consistency samples must be k cache entries, never one
    replayed k times (that would fake perfect agreement)."""
    cache = DiskCache(tmp_path / "c.jsonl")
    client = CachedLLMClient(
        MockLLMProvider(), cache=cache, namespace="t", semaphore=asyncio.Semaphore(2)
    )
    request = ClassifyRequest(
        topic="t", step_type="s", correct_step={}, student_step={}, candidates=[],
        sampling_temperature=0.7,
    )  # fmt: skip
    await client.classify(request)
    await client.classify(request)
    lines = (tmp_path / "c.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert lines[0].split('"key": "')[1][:64] == lines[1].split('"key": "')[1][:64]
    assert '#1"' in lines[0] and '#2"' in lines[1]


def test_ir_metrics_known_values() -> None:
    q = RetrievalQuery(topic="t", step_type="s", query="q", situation={})
    hits = [
        JudgedHit(query=q, rank=1, passage_id="a", cosine=0.9, grade=0),
        JudgedHit(query=q, rank=2, passage_id="b", cosine=0.8, grade=2),
        JudgedHit(query=q, rank=3, passage_id="c", cosine=0.7, grade=1),
    ]
    m = ir_metrics(hits, top_k=3)
    assert m["hit_at_1"] == 0.0
    assert m["hit_at_3"] == 1.0
    assert m["mrr_at_3"] == pytest.approx(0.5)
    # DCG = 0 + 3/log2(3) + 1/log2(4); IDCG = 3 + 1/log2(3) + 0
    assert m["ndcg_at_3"] == pytest.approx((3 / 1.5849625 + 0.5) / (3 + 1 / 1.5849625), abs=1e-3)


async def test_llm_stage_harness_runs_end_to_end_on_the_mock_provider(tmp_path: Path) -> None:
    cases = select_cases(inject_all(PROBLEMS), per_bug=0, slips=2, seed=1)
    cases += [c for c in inject_all(PROBLEMS) if c.true_bug_code == "B1-smaller-from-larger"][:1]
    results = await evaluate_cases(
        cases,
        problems={p.problem_id: p for p in PROBLEMS},
        tutor=MockLLMProvider(),
        judge=None,
        cache=DiskCache(tmp_path / "cache.jsonl"),
        concurrency=2,
        misconceptions=load_misconceptions(),
    )
    assert all(r.error is None for r in results), [r.error for r in results]
    for r in results:
        assert r.message
        assert r.decide_returned == 3  # default SELF_CONSISTENCY_SAMPLES
        assert r.decide_correct is not None
    bug = next(r for r in results if r.case.true_bug_code)
    assert bug.runtime_source == "rule"
