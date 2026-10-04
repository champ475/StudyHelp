"""Fits every pipeline stage's confidence calibrator and evaluates it
(ARCHITECTURE.md D86). Writes:

- `src/studyhelp/seed/fixtures/calibration/calibration.json` — the committed
  artifact the runtime loads (merged: re-running one stage keeps the others).
- `../docs/evaluation/confidence_report.md` — the generated, committed report
  with every number the paper cites (method, n, 95% intervals, ECE / Brier /
  AUROC for the legacy D84 score vs the calibrated one).
- `../docs/evaluation/rag_relevance_judgments.csv` — pooled relevance
  judgments by passage id (no textbook text, D83).
- `eval_output/` (gitignored) — full per-case detail including generated
  messages and textbook text, plus `human_review/*.csv` for the human
  agreement subset (`scripts/score_human_agreement.py`).

Stages (`--stages`, comma-separated, default all):
  deterministic  verify + buggy-rule classify (Class 5). No LLM calls, seconds.
  engine         Classes 6–12: engine verifier by grade band + malrule and
                 proof-error classifiers (D109). No LLM calls, minutes.
  llm            classify (LLM path), decide, generate (+ judge rubric).
  rag            retrieval IR metrics + cosine calibrator/threshold + RAGAS.
                 Reuses `eval_output/llm_cases.jsonl` if `llm` isn't re-run.

LLM calls are cached in `eval_cache/` so an interrupted, rate-limited run
resumes where it stopped. Calibrated-score metrics are computed out-of-fold
(5-fold cross-fitting) — never on the same examples a calibrator was fitted
on — and the shipped calibrator is then fitted on all examples.

Usage (from backend/):
  python scripts/run_calibration.py --stages deterministic
  python scripts/run_calibration.py --stages llm,rag --per-bug 4 --slips 40
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import dataclasses
import json
import random
import subprocess
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from studyhelp.calibration.artifact import SCHEMA_VERSION
from studyhelp.calibration.calibrators import (
    POOLED_KEY,
    BinnedCalibrator,
    IsotonicCalibrator,
    PlattCalibrator,
    TableCalibrator,
)
from studyhelp.calibration.metrics import (
    auroc,
    brier_score,
    expected_calibration_error,
    maximum_calibration_error,
    reliability_bins,
)
from studyhelp.calibration.scoring import GENERATE_FEATURES, generate_raw
from studyhelp.classification.malrules.library import load_malrules
from studyhelp.config import get_settings
from studyhelp.curriculum.profiles import profile_for_class
from studyhelp.dialogue.orchestrator import MAX_GATE_REGENERATION_ATTEMPTS
from studyhelp.evaluation.bug_injection import InjectedCase, inject_all
from studyhelp.evaluation.deterministic import (
    bug_spec_coverage,
    build_verify_cases,
    rule_confusion,
    run_rule_cases,
    run_verify_cases,
)
from studyhelp.evaluation.engine_eval import (
    build_engine_cases,
    classifier_counts,
    run_engine_cases,
)
from studyhelp.evaluation.judge import RUBRIC_ITEMS, Judge
from studyhelp.evaluation.llm_infra import DiskCache
from studyhelp.evaluation.llm_stages import LLMCaseResult, evaluate_cases, select_cases
from studyhelp.llm.client import build_llm_client
from studyhelp.seed.loader import load_legacy_problems, load_misconceptions, load_problems
from studyhelp.verification.engine.validation import is_engine_problem

BACKEND = Path(__file__).resolve().parents[1]
ARTIFACT = BACKEND / "src" / "studyhelp" / "seed" / "fixtures" / "calibration" / "calibration.json"
REPORT_DIR = BACKEND.parent / "docs" / "evaluation"
OUTPUT_DIR = BACKEND / "eval_output"
CACHE_DIR = BACKEND / "eval_cache"
FOLDS = 5


# ---------------------------------------------------------------------------
# Metrics helpers
# ---------------------------------------------------------------------------


def score_metrics(scores: Sequence[float], labels: Sequence[bool]) -> dict[str, Any]:
    y = [1.0 if v else 0.0 for v in labels]
    s = [float(min(1.0, max(0.0, v))) for v in scores]
    if not y:
        return {"n": 0}
    au = auroc(s, y)
    return {
        "n": len(y),
        "accuracy": round(float(np.mean(y)), 4),
        "mean_confidence": round(float(np.mean(s)), 4),
        "ece": round(expected_calibration_error(s, y), 4),
        "mce": round(maximum_calibration_error(s, y), 4),
        "brier": round(brier_score(s, y), 4),
        "auroc": None if au is None else round(au, 4),
    }


def folds(n: int, seed: int) -> list[int]:
    order = list(range(n))
    random.Random(seed).shuffle(order)
    assignment = [0] * n
    for position, index in enumerate(order):
        assignment[index] = position % FOLDS
    return assignment


def out_of_fold(
    n: int,
    seed: int,
    fit_apply: Callable[[list[int], list[int]], list[float]],
) -> list[float]:
    """Cross-fitting: each example's calibrated score comes from a
    calibrator fitted on the other folds only."""
    assignment = folds(n, seed)
    result = [0.0] * n
    for fold in range(FOLDS):
        train = [i for i in range(n) if assignment[i] != fold]
        test = [i for i in range(n) if assignment[i] == fold]
        if not test:
            continue
        for index, value in zip(test, fit_apply(train, test), strict=True):
            result[index] = value
    return result


def oof_binned(keys: list[str], labels: list[bool], seed: int) -> list[float]:
    def fit_apply(train: list[int], test: list[int]) -> list[float]:
        cal = BinnedCalibrator.fit([keys[i] for i in train], [labels[i] for i in train])
        return [cal.apply(keys[i]).probability for i in test]

    return out_of_fold(len(keys), seed, fit_apply)


def oof_isotonic(scores: list[float], labels: list[bool], seed: int) -> list[float]:
    def fit_apply(train: list[int], test: list[int]) -> list[float]:
        cal = IsotonicCalibrator.fit([scores[i] for i in train], [labels[i] for i in train])
        return [cal.apply(scores[i]).probability for i in test]

    return out_of_fold(len(scores), seed, fit_apply)


def oof_platt(features: list[list[float]], labels: list[bool], seed: int) -> list[float]:
    def fit_apply(train: list[int], test: list[int]) -> list[float]:
        if len({labels[i] for i in train}) < 2:
            rate = float(np.mean([labels[i] for i in train]))
            return [rate for _ in test]
        cal = PlattCalibrator.fit(
            list(GENERATE_FEATURES), [features[i] for i in train], [labels[i] for i in train]
        )
        return [
            cal.apply(dict(zip(GENERATE_FEATURES, features[i], strict=True))).probability
            for i in test
        ]

    return out_of_fold(len(features), seed, fit_apply)


def reliability_table(scores: Sequence[float], labels: Sequence[bool]) -> list[dict[str, Any]]:
    return [
        {
            "bin": f"[{b.lower:.1f}, {b.upper:.1f}]",
            "n": b.count,
            "mean_confidence": round(b.mean_confidence, 4),
            "accuracy": round(b.accuracy, 4),
        }
        for b in reliability_bins(list(scores), [1.0 if v else 0.0 for v in labels])
    ]


def comparison(
    labels: list[bool], variants: dict[str, Sequence[float]]
) -> dict[str, dict[str, Any]]:
    return {name: score_metrics(values, labels) for name, values in variants.items()}


# ---------------------------------------------------------------------------
# Deterministic stages
# ---------------------------------------------------------------------------


def rule_posterior_table(
    cases: list[InjectedCase], seed: int, prior: float = 0.5
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Per-rule P(fired rule is the true bug | it fired), by Bayes with the
    measured sensitivity (TP rate on its own injections) and false-fire rate
    (on every other case at its step type: other bugs' injections + slips),
    each a Jeffreys Beta posterior, under a stated prior probability that a
    wrong step at that step type is this bug. Monte Carlo over both Betas
    gives the 95% interval. The prior is reported, and posteriors at 0.25 /
    0.75 are reported alongside as a sensitivity analysis."""
    outcomes = run_rule_cases(cases)
    rng = np.random.default_rng(seed)
    from studyhelp.classification.rule_matcher import _MATCHERS

    entries: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    pooled_tp = pooled_fn = pooled_fp = pooled_tn = 0
    for spec in _MATCHERS:
        at_step = [o for o in outcomes if o.case.step_type == spec.applies_to]
        tp = sum(
            1
            for o in at_step
            if o.case.true_bug_code == spec.bug_code and o.fired_bug_code == spec.bug_code
        )
        fn = sum(
            1
            for o in at_step
            if o.case.true_bug_code == spec.bug_code and o.fired_bug_code != spec.bug_code
        )
        fp = sum(
            1
            for o in at_step
            if o.case.true_bug_code != spec.bug_code and o.fired_bug_code == spec.bug_code
        )
        tn = sum(
            1
            for o in at_step
            if o.case.true_bug_code != spec.bug_code and o.fired_bug_code != spec.bug_code
        )
        fp_by_origin = Counter(
            (o.case.true_bug_code or "slip")
            for o in at_step
            if o.case.true_bug_code != spec.bug_code and o.fired_bug_code == spec.bug_code
        )
        pooled_tp, pooled_fn, pooled_fp, pooled_tn = (
            pooled_tp + tp, pooled_fn + fn, pooled_fp + fp, pooled_tn + tn,
        )  # fmt: skip
        entry, row = _posterior_entry(tp, fn, fp, tn, prior, rng)
        entries[f"rule={spec.bug_code}"] = entry
        rows.append(
            {
                "bug_code": spec.bug_code,
                "step_type": spec.applies_to,
                "tp": tp,
                "fn": fn,
                "fp": fp,
                "tn": tn,
                "false_fires_by_origin": dict(fp_by_origin),
                **row,
            }
        )
    entries[POOLED_KEY], _ = _posterior_entry(
        pooled_tp, pooled_fn, pooled_fp, pooled_tn, prior, rng
    )
    return entries, rows


def _posterior_entry(
    tp: int, fn: int, fp: int, tn: int, prior: float, rng: np.random.Generator
) -> tuple[dict[str, Any], dict[str, Any]]:
    sens = rng.beta(tp + 0.5, fn + 0.5, 20000)
    fpr = rng.beta(fp + 0.5, tn + 0.5, 20000)

    def post(p: float) -> np.ndarray:
        return sens * p / (sens * p + fpr * (1 - p))

    draws = post(prior)
    entry = {
        "probability": round(float(draws.mean()), 4),
        "ci95": [
            round(float(np.percentile(draws, 2.5)), 4),
            round(float(np.percentile(draws, 97.5)), 4),
        ],
        "n": tp + fn + fp + tn,
    }
    row = {
        "sensitivity": round((tp + 0.5) / (tp + fn + 1), 4),
        "false_fire_rate": round((fp + 0.5) / (fp + tn + 1), 4),
        "posterior_prior_0.5": entry["probability"],
        "ci95": entry["ci95"],
        "posterior_prior_0.25": round(float(post(0.25).mean()), 4),
        "posterior_prior_0.75": round(float(post(0.75).mean()), 4),
    }
    return entry, row


def run_deterministic(seed: int) -> tuple[dict[str, Any], dict[str, Any]]:
    problems = load_legacy_problems()
    verify_cases = build_verify_cases(problems)
    verify_out = run_verify_cases(problems, verify_cases)
    tiers = [o.tier for o in verify_out]
    labels = [o.correct for o in verify_out]
    verify_cal = BinnedCalibrator.fit(tiers, labels)
    oof = oof_binned(tiers, labels, seed)
    verify_misses = [
        {
            "problem_id": o.case.problem_id,
            "accepted": list(o.case.accepted_step_ids),
            "text": o.case.text,
            "origin": o.case.origin,
            "tier": o.tier,
            "truth_valid": o.case.truth_valid,
        }
        for o in verify_out
        if not o.correct and o.tier != "tier=passthrough_low_agreement"
    ]
    verify_stage = {
        "calibrator": verify_cal.to_dict(),
        "raw_signal": "verifier tier (decision path) — VerifyResult.confidence kept as raw",
        "label": "verdict (is_valid) equals the independent oracle: submission equals some reachable node's correct step",
        "dataset": {
            "cases": len(verify_cases),
            "origins": dict(Counter(c.origin.split(":")[0] for c in verify_cases)),
            "topics": len({c.topic for c in verify_cases}),
        },
        "evaluation": comparison(
            labels,
            {
                "legacy_d84": [o.legacy_raw for o in verify_out],
                "raw_d86": [o.raw for o in verify_out],
                "calibrated_oof": oof,
            },
        ),
        "reliability_calibrated_oof": reliability_table(oof, labels),
        "verdict_errors_outside_passthrough": verify_misses,
    }

    injected = inject_all(problems)
    table, rule_rows = rule_posterior_table(injected, seed)
    fired = [o for o in run_rule_cases(injected) if o.fired_bug_code is not None]
    rule_stage = {
        "calibrator": {
            **TableCalibrator(entries=table).to_dict(),
            "method": "bayes(sensitivity,false_fire_rate;prior=0.5)",
        },
        "raw_signal": "matched buggy-rule bug code (first match wins)",
        "label": "fired rule == rule that generated the injected wrong step (slips: no rule)",
        "prior": 0.5,
        "dataset": {
            "cases": len(injected),
            "bug_injections": sum(1 for c in injected if c.true_bug_code),
            "slips": sum(1 for c in injected if not c.true_bug_code),
            "per_bug_code": bug_spec_coverage(injected),
        },
        "per_rule": rule_rows,
        "confusion_fired_vs_true": rule_confusion(run_rule_cases(injected)),
        "evaluation_on_fired_cases_unweighted_mix": comparison(
            [o.correct for o in fired],
            {
                "legacy_d84": [1.0 for _ in fired],
                "calibrated": [table[f"rule={o.fired_bug_code}"]["probability"] for o in fired],
            },
        ),
    }
    return {"verify": verify_stage, "classify_rule": rule_stage}, {}


def run_engine(seed: int) -> dict[str, Any]:
    """Classes 6–12 (D109): the engine verifier calibrated per grade band ×
    tier (plus the tier pooled over bands as a fallback key), and the
    deterministic classifiers — malrules (keyed by every spec's bug code,
    through its transform) and the proof-error notes — as Bayes posteriors
    from sensitivity and false-fire rate, exactly as D86 did for Class 5."""
    problems = [p for p in load_problems() if is_engine_problem(p)]
    cases = build_engine_cases(problems, seed=seed)
    outcomes = run_engine_cases(problems, cases)
    band_keys = [o.tier for o in outcomes]
    tier_keys = [o.tier.split("|", 1)[1] for o in outcomes]
    labels = [o.correct for o in outcomes]
    verify_cal = BinnedCalibrator.fit(band_keys + tier_keys, labels + labels)
    oof = oof_binned(band_keys, labels, seed)
    misses = [
        {
            "problem_id": o.case.problem_id,
            "origin": o.case.origin,
            "tier": o.tier,
            "truth_valid": o.case.truth_valid,
            "fields": o.case.fields,
        }
        for o in outcomes
        if not o.correct and "passthrough" not in o.tier
    ]
    verify_stage = {
        "calibrator": verify_cal.to_dict(),
        "raw_signal": "engine verifier tier (decision path) × grade band; VerifyResult.confidence kept as raw",
        "label": "verdict equals construction truth, cross-checked by an independent sympy oracle (D109)",
        "dataset": {
            "cases": len(cases),
            "problems": len(problems),
            "by_band": dict(Counter(c.band for c in cases)),
            "origins": dict(
                Counter(c.origin.split(":")[0] + ":" + c.origin.split(":")[-1] for c in cases)
            ),
        },
        "evaluation": comparison(
            labels,
            {"raw_d86": [o.raw for o in outcomes], "calibrated_oof": oof},
        ),
        "reliability_calibrated_oof": reliability_table(oof, labels),
        "verdict_errors_outside_passthrough": misses[:50],
    }

    rng = np.random.default_rng(seed)
    counts = classifier_counts(outcomes)
    by_code: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    pooled = Counter()
    for code, c in counts.items():
        entry, row = _posterior_entry(c["tp"], c["fn"], c["fp"], c["tn"], 0.5, rng)
        by_code[code] = entry
        pooled.update(c)
        rows.append({"bug_code": code, **c, "false_fires_by_origin": {}, **row})
    table: dict[str, Any] = {}
    for spec in load_malrules():
        if spec.transform in by_code:
            table[f"rule={spec.bug_code}"] = by_code[spec.transform]
    for code, entry in by_code.items():
        if code.startswith("PROOF-"):
            table[f"rule={code}"] = entry
    table[POOLED_KEY], _ = _posterior_entry(
        pooled["tp"], pooled["fn"], pooled["fp"], pooled["tn"], 0.5, rng
    )
    classify_stage = {
        "calibrator": {
            **TableCalibrator(entries=table).to_dict(),
            "method": "bayes(sensitivity,false_fire_rate;prior=0.5)",
        },
        "raw_signal": "fired malrule (by its transform) or proof-error verifier note",
        "label": "fired rewrite == the rewrite that generated the invalid line (+1 slips: none)",
        "prior": 0.5,
        "dataset": {
            "invalid_cases": sum(1 for o in outcomes if not o.case.truth_valid),
            "injections_by_code": dict(
                Counter(o.case.true_bug for o in outcomes if o.case.true_bug)
            ),
        },
        "per_rule": rows,
    }
    return {"verify_engine": verify_stage, "classify_malrule": classify_stage}


# ---------------------------------------------------------------------------
# LLM stages
# ---------------------------------------------------------------------------


def _result_to_json(result: LLMCaseResult) -> dict[str, Any]:
    return dataclasses.asdict(result)


def _result_from_json(data: dict[str, Any]) -> LLMCaseResult:
    case = InjectedCase(**data.pop("case"))
    return LLMCaseResult(case=case, **data)


async def run_llm(args: argparse.Namespace) -> list[LLMCaseResult]:
    settings = get_settings()
    if settings.llm_provider != "groq" or not settings.groq_api_key:
        raise SystemExit("llm stage needs LLM_PROVIDER=groq and GROQ_API_KEY (real calls).")
    problems = load_legacy_problems()
    misconceptions = load_misconceptions()
    cases = select_cases(
        inject_all(problems), per_bug=args.per_bug, slips=args.slips, seed=args.seed
    )
    cache = DiskCache(CACHE_DIR / "llm_calls.jsonl")
    judge = Judge(
        api_key=settings.groq_api_key,
        model=settings.eval_judge_model,
        cache=cache,
        semaphore=asyncio.Semaphore(args.concurrency),
    )
    results = await evaluate_cases(
        cases,
        problems={p.problem_id: p for p in problems},
        tutor=build_llm_client(),
        judge=judge,
        cache=cache,
        concurrency=args.concurrency,
        misconceptions=misconceptions,
    )
    OUTPUT_DIR.mkdir(exist_ok=True)
    with (OUTPUT_DIR / "llm_cases.jsonl").open("w", encoding="utf-8") as fh:
        for r in results:
            fh.write(json.dumps(_result_to_json(r)) + "\n")
    return results


def load_llm_results() -> list[LLMCaseResult]:
    path = OUTPUT_DIR / "llm_cases.jsonl"
    if not path.exists():
        return []
    return [
        _result_from_json(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def fit_llm_stages(results: list[LLMCaseResult], seed: int) -> dict[str, Any]:
    stages: dict[str, Any] = {}
    ok = [r for r in results if r.error is None]
    errors = [r for r in results if r.error is not None]

    # classify_llm
    cl = [r for r in ok if r.classify_correct is not None]
    keys = [
        f"{r.classify_source}:agreement={r.classify_agreeing}/{r.classify_returned}" for r in cl
    ]
    labels = [bool(r.classify_correct) for r in cl]
    if cl:
        stages["classify_llm"] = {
            "calibrator": BinnedCalibrator.fit(keys, labels).to_dict(),
            "raw_signal": "self-consistency agreement with the temperature-0 answer, by output kind",
            "label": "closed-set pick (or none) == misconception that generated the case; rule matcher held out",
            "dataset": {
                "cases": len(cl),
                "bug_cases": sum(1 for r in cl if r.case.true_bug_code),
                "slip_cases": sum(1 for r in cl if not r.case.true_bug_code),
            },
            "evaluation": comparison(
                labels,
                {
                    "legacy_d84": [
                        (1.0 / r.classify_candidates if r.classify_candidates else 0.0)
                        if r.classify_source == "llm"
                        else 0.0
                        for r in cl
                    ],
                    "raw_d86": [r.classify_agreeing / r.classify_returned for r in cl],
                    "calibrated_oof": oof_binned(keys, labels, seed),
                },
            ),
            "accuracy_by_origin": {
                "bug": _rate([r.classify_correct for r in cl if r.case.true_bug_code]),
                "slip": _rate([r.classify_correct for r in cl if not r.case.true_bug_code]),
            },
        }

    # decide
    de = [r for r in ok if r.decide_correct is not None]
    d_keys = [f"agreement={r.decide_agreeing}/{r.decide_returned}" for r in de]
    d_labels = [bool(r.decide_correct) for r in de]
    if de:
        stages["decide"] = {
            "calibrator": BinnedCalibrator.fit(d_keys, d_labels).to_dict(),
            "raw_signal": "self-consistency agreement on error_type",
            "label": "error_type consistent with construction: injected bug -> not 'careless'; slip -> 'careless'",
            "dataset": {"cases": len(de)},
            "evaluation": comparison(
                d_labels,
                {
                    # D84's proxy is 1.0 on every first attempt — which every eval case is.
                    "legacy_d84": [1.0 for _ in de],
                    "raw_d86": [r.decide_agreeing / r.decide_returned for r in de],
                    "calibrated_oof": oof_binned(d_keys, d_labels, seed),
                },
            ),
            "error_type_by_origin": {
                "bug": dict(Counter(r.decide_error_type for r in de if r.case.true_bug_code)),
                "slip": dict(Counter(r.decide_error_type for r in de if not r.case.true_bug_code)),
            },
            "pending": "recalibrate against behavioural outcome (resolved within turn budget) once pilot data exists",
        }

    # generate
    ge = [r for r in ok if r.generate_correct is not None and r.readability_grade is not None]
    # This evaluation set is Class 5 only; per-band refits come with each
    # grade's phase (ARCHITECTURE.md D89).
    max_grade = get_settings().readability_max_grade or profile_for_class(5).readability_ceiling
    feats = [
        [
            float(r.attempts_used),
            round(max(-5.0, min(10.0, max_grade - (r.readability_grade or 0.0))), 3),
            1.0 if r.textbook_grounded else 0.0,
        ]
        for r in ge
    ]
    g_labels = [bool(r.generate_correct) for r in ge]
    if ge:
        if len(set(g_labels)) > 1:
            cal_dict = PlattCalibrator.fit(list(GENERATE_FEATURES), feats, g_labels).to_dict()
        else:
            # One-class labels: Platt is undefined; ship the base rate as a
            # constant-bias model rather than a spurious fit.
            rate = (sum(g_labels) + 0.5) / (len(g_labels) + 1)
            cal_dict = PlattCalibrator(
                feature_names=list(GENERATE_FEATURES),
                weights=[0.0] * len(GENERATE_FEATURES),
                bias=float(np.log(rate / (1 - rate))),
                n=len(g_labels),
            ).to_dict()
        raw = [
            generate_raw(
                attempts_used=r.attempts_used,
                exhausted=False,
                max_attempts=MAX_GATE_REGENERATION_ATTEMPTS,
            )
            for r in ge
        ]
        stages["generate"] = {
            "calibrator": cal_dict,
            "raw_signal": "gate features: attempts_used, readability margin, textbook grounded",
            "label": "judge rubric: all items pass",
            "judge_model": get_settings().eval_judge_model,
            "dataset": {"cases": len(ge), "gate_exhausted": sum(1 for r in ok if r.exhausted)},
            "evaluation": comparison(
                g_labels,
                {"legacy_d84": raw, "calibrated_oof": oof_platt(feats, g_labels, seed)},
            ),
            "rubric_item_pass_rates": {
                item: _rate([bool(r.rubric.get(item)) for r in ge]) for item in RUBRIC_ITEMS
            },
            "attempts_distribution": dict(Counter(r.attempts_used for r in ge)),
        }
    stages["_llm_run"] = {
        "cases": len(results),
        "errors": len(errors),
        "error_samples": [r.error for r in errors[:5]],
        "tutor_model": get_settings().groq_model,
        "self_consistency_samples": get_settings().self_consistency_samples,
        "self_consistency_temperature": get_settings().self_consistency_temperature,
    }
    return stages


def _rate(values: Sequence[bool | None]) -> dict[str, Any]:
    vals = [bool(v) for v in values if v is not None]
    from studyhelp.calibration.metrics import wilson_interval

    k, n = sum(vals), len(vals)
    low, high = wilson_interval(k, n)
    return {"rate": round(k / n, 4) if n else None, "n": n, "ci95": [round(low, 4), round(high, 4)]}


# ---------------------------------------------------------------------------
# RAG
# ---------------------------------------------------------------------------


async def run_rag(
    args: argparse.Namespace, llm_results: list[LLMCaseResult]
) -> tuple[dict[str, Any], dict[str, Any]]:
    from studyhelp.evaluation.rag_eval import (
        RELEVANT_GRADE,
        build_queries,
        ir_metrics,
        judge_retrieval,
        ragas_scores,
    )

    settings = get_settings()
    if not settings.groq_api_key:
        raise SystemExit("rag stage needs GROQ_API_KEY for the judge.")
    problems = load_legacy_problems()
    queries = build_queries(problems)
    if not queries:
        raise SystemExit(
            "No RAG corpus/index built — run scripts/build_rag_corpus.py + build_rag_index.py."
        )
    cache = DiskCache(CACHE_DIR / "llm_calls.jsonl")
    judge = Judge(
        api_key=settings.groq_api_key,
        model=settings.eval_judge_model,
        cache=cache,
        semaphore=asyncio.Semaphore(args.concurrency),
    )
    hits = await judge_retrieval(queries, judge=judge, top_k=args.top_k)
    scores = [h.cosine for h in hits]
    labels = [h.grade >= RELEVANT_GRADE for h in hits]
    iso = IsotonicCalibrator.fit(scores, labels)
    threshold = iso.smallest_score_reaching(args.target_precision)
    top1 = [h for h in hits if h.rank == 1]
    oof_all = oof_isotonic(scores, labels, args.seed)
    top1_idx = [i for i, h in enumerate(hits) if h.rank == 1]

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    with (REPORT_DIR / "rag_relevance_judgments.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["topic", "step_type", "query", "rank", "passage_id", "cosine", "judge_grade"]
        )
        for h in hits:
            writer.writerow(
                [
                    h.query.topic,
                    h.query.step_type,
                    h.query.query,
                    h.rank,
                    h.passage_id,
                    h.cosine,
                    h.grade,
                ]
            )
    _export_relevance_review(hits, args.seed)

    stage = {
        "calibrator": iso.to_dict(),
        "raw_signal": "top-1 cosine similarity (all-MiniLM-L6-v2)",
        "label": f"judge grade >= {RELEVANT_GRADE} (passage explains this step's concept)",
        "judge_model": settings.eval_judge_model,
        "dataset": {"queries": len(queries), "judged_pairs": len(hits), "top_k": args.top_k},
        "evaluation_all_pairs": comparison(
            labels, {"raw_cosine": scores, "calibrated_oof": oof_all}
        ),
        "evaluation_top1": comparison(
            [labels[i] for i in top1_idx],
            {
                "raw_cosine": [scores[i] for i in top1_idx],
                "calibrated_oof": [oof_all[i] for i in top1_idx],
            },
        ),
    }
    precision_at_threshold = None
    if threshold is not None:
        accepted = [h for h in top1 if h.cosine >= threshold]
        precision_at_threshold = _rate([h.grade >= RELEVANT_GRADE for h in accepted])
    rag = {
        "threshold": {
            "value": threshold,
            "target_precision": args.target_precision,
            "rule": "lowest cosine t with Jeffreys-posterior precision of all judged pairs scoring >= t at or above target",
            "fallback_if_null": settings.rag_confidence_threshold,
            "top1_coverage_at_threshold": (
                round(sum(1 for h in top1 if h.cosine >= threshold) / len(top1), 4)
                if threshold is not None and top1
                else None
            ),
            "top1_precision_at_threshold": precision_at_threshold,
        },
        "retrieval_ir_metrics": ir_metrics(hits, top_k=args.top_k),
    }
    if llm_results and not args.skip_ragas:
        ragas = await ragas_scores(
            [r for r in llm_results if r.error is None],
            misconceptions=load_misconceptions(),
            api_key=settings.groq_api_key,
            judge_model=settings.eval_judge_model,
            embedding_model=settings.rag_embedding_model,
            cache_dir=str(CACHE_DIR / "ragas"),
            concurrency=args.concurrency,
        )
        per_case = ragas.pop("per_case")
        OUTPUT_DIR.mkdir(exist_ok=True)
        (OUTPUT_DIR / "ragas_per_case.json").write_text(
            json.dumps(per_case, indent=1), encoding="utf-8"
        )
        rag["ragas"] = ragas
    return {"textbook_lookup": stage}, rag


def _export_relevance_review(hits: list[Any], seed: int, n: int = 40) -> None:
    from studyhelp.rag.retrieval import _load_topic_corpus

    rng = random.Random(seed)
    sample = rng.sample(hits, min(n, len(hits)))
    out = OUTPUT_DIR / "human_review"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "rag_relevance.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "situation", "passage_text", "judge_grade", "human_grade"])
        for i, h in enumerate(sample):
            corpus = _load_topic_corpus(h.query.topic)
            text = corpus.passages_by_id[h.passage_id].text if corpus else ""
            writer.writerow([i, json.dumps(h.query.situation), text, h.grade, ""])


def _export_rubric_review(results: list[LLMCaseResult], seed: int, n: int = 30) -> None:
    rated = [r for r in results if r.rubric and r.message]
    sample = random.Random(seed).sample(rated, min(n, len(rated)))
    out = OUTPUT_DIR / "human_review"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "generate_rubric.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["id", "topic", "step_type", "correct_step", "student_step", "message"]
            + [f"judge_{i}" for i in RUBRIC_ITEMS]
            + [f"human_{i}" for i in RUBRIC_ITEMS]
        )
        for i, r in enumerate(sample):
            writer.writerow(
                [
                    i,
                    r.case.topic,
                    r.case.step_type,
                    json.dumps(r.case.correct),
                    json.dumps(r.case.student),
                    r.message,
                ]
                + [int(bool(r.rubric.get(item))) for item in RUBRIC_ITEMS]
                + ["" for _ in RUBRIC_ITEMS]
            )


# ---------------------------------------------------------------------------
# Artifact + report
# ---------------------------------------------------------------------------


def _git_commit() -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=BACKEND,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def write_artifact(
    stages: dict[str, Any], rag: dict[str, Any] | None, args: argparse.Namespace
) -> dict[str, Any]:
    existing: dict[str, Any] = {}
    if ARTIFACT.exists():
        existing = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    merged_stages = {**existing.get("stages", {}), **stages}
    settings = get_settings()
    artifact = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_by": "backend/scripts/run_calibration.py",
        "git_commit": _git_commit(),
        "seed": args.seed,
        "folds": FOLDS,
        "models": {
            "tutor": settings.groq_model,
            "judge": settings.eval_judge_model,
            "embedding": settings.rag_embedding_model,
        },
        "stages": merged_stages,
        "rag": rag if rag is not None else existing.get("rag", {}),
        "judge_agreement": existing.get("judge_agreement", {}),
    }
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps(artifact, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    return artifact


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--stages", default="deterministic,engine,llm,rag")
    parser.add_argument("--per-bug", type=int, default=4)
    parser.add_argument("--slips", type=int, default=40)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--target-precision", type=float, default=0.8)
    parser.add_argument("--skip-ragas", action="store_true")
    args = parser.parse_args()
    wanted = {s.strip() for s in args.stages.split(",") if s.strip()}

    stages: dict[str, Any] = {}
    rag: dict[str, Any] | None = None
    if "deterministic" in wanted:
        det, _ = run_deterministic(args.seed)
        stages.update(det)
        print("deterministic: verify + classify_rule fitted")
    if "engine" in wanted:
        stages.update(run_engine(args.seed))
        print("engine: verify_engine + classify_malrule fitted (Classes 6-12)")
    llm_results: list[LLMCaseResult] = []
    if "llm" in wanted:
        llm_results = asyncio.run(run_llm(args))
        fitted = fit_llm_stages(llm_results, args.seed)
        stages.update(fitted)
        _export_rubric_review(llm_results, args.seed)
        print(f"llm: {len(llm_results)} cases evaluated")
    elif "rag" in wanted:
        llm_results = load_llm_results()
    if "rag" in wanted:
        rag_stage, rag = asyncio.run(run_rag(args, llm_results))
        stages.update(rag_stage)
        print("rag: retrieval judged, calibrator + threshold fitted")
    artifact = write_artifact(stages, rag, args)

    from report_calibration import write_report  # sibling script module

    write_report(artifact, REPORT_DIR / "confidence_report.md")
    print(f"wrote {ARTIFACT.relative_to(BACKEND)} and {REPORT_DIR / 'confidence_report.md'}")


if __name__ == "__main__":
    main()
