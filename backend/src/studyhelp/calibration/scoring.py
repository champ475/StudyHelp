"""Per-stage raw signal -> `StageConfidence` (ARCHITECTURE.md D86).

One function per stage. Each defines the stage's *raw signal* (a
measurement taken at runtime) and the calibrator key it maps through. The
label every calibrator was fitted against is documented next to each
function and in docs/confidence_methodology.md; the fitting itself lives in
`evaluation/` + `scripts/run_calibration.py`, never here.
"""

from __future__ import annotations

from typing import Literal

from studyhelp.calibration.artifact import (
    calibrate_binned,
    calibrate_binned_first,
    calibrate_isotonic,
    calibrate_platt,
)
from studyhelp.calibration.stage import StageConfidence
from studyhelp.schemas.verify import VerifyResult

VerifyTier = Literal[
    "exact_frontier",
    "exact_non_adjacent",
    "reject_field_mismatch",
    "passthrough_low_agreement",
    "reject_malformed",
    "reject_other",
    "valid_intermediate",
    "passthrough_unrecognised",
]


def verify_tier(result: VerifyResult) -> VerifyTier:
    """The verifier's decision path, recovered from its structured output.
    Every topic's verifier returns one of these shapes."""
    signal = result.error_signal
    if result.is_valid:
        if signal is not None and signal.note == "low_confidence_passthrough":
            return "passthrough_low_agreement"
        if signal is not None and signal.note == "non_adjacent_valid_match":
            return "exact_non_adjacent"
        if signal is not None and signal.note in ("valid_intermediate_line", "restated_given"):
            return "valid_intermediate"
        if signal is not None and signal.note == "proof:unrecognised_statement":
            return "passthrough_unrecognised"
        return "exact_frontier"
    if signal is not None and signal.kind == "field_mismatch":
        return "reject_field_mismatch"
    if signal is not None and signal.kind == "malformed":
        return "reject_malformed"
    return "reject_other"


def score_verify(result: VerifyResult, *, student_class: int = 5) -> StageConfidence:
    """Label: the verdict (`is_valid`) equals the ground truth "this
    submission is a correct step at some reachable node" on the labeled
    verify evaluation set. Key: the verdict tier.

    Class 5's verifiers and the Class 6–12 engine (D91) are different
    populations, so each has its own calibrator: `verify` (Class 5) and
    `verify_engine` (D109), keyed by grade band × tier, falling back to the
    tier pooled over bands — never one fitted on the other."""
    tier = verify_tier(result)
    if student_class != 5:
        from studyhelp.curriculum.profiles import profile_for_class

        band = profile_for_class(student_class).band
        return calibrate_binned_first(
            "verify_engine",
            keys=[f"band={band}|tier={tier}", f"tier={tier}"],
            raw=result.confidence,
        )
    return calibrate_binned("verify", key=f"tier={tier}", raw=result.confidence)


def score_classify_rule(bug_code: str, *, student_class: int = 5) -> StageConfidence:
    """Label: the matched buggy rule is the rule that generated the wrong
    step, on the bug-injection evaluation set (which also contains random
    single-field slips no rule generated, so a signature that fires on
    those is penalised). Key: the rule's bug code; unseen codes fall back
    to the pooled estimate across all rules."""
    if student_class != 5:
        # Class 6–12 malrules (D92) and proof-error codes (D102) have their
        # own bug-injection set and table (D109).
        return calibrate_binned("classify_malrule", key=f"rule={bug_code}", raw=1.0)
    return calibrate_binned("classify_rule", key=f"rule={bug_code}", raw=1.0)


def score_classify_llm(
    *, source: Literal["llm", "novel"], agreeing: int, returned: int
) -> StageConfidence:
    """Label: the closed-set LLM classification (a misconception id, or
    "none of these" for `source="novel"`) equals the ground-truth
    misconception, with the buggy-rule matcher held out so every injected
    bug reaches the LLM. Key: output kind x self-consistency agreement."""
    return calibrate_binned(
        "classify_llm", key=f"{source}:agreement={agreeing}/{returned}", raw=agreeing / returned
    )


def score_textbook_lookup(cosine: float) -> StageConfidence:
    """Label: the top-1 retrieved passage is judged relevant to the query
    (pooled LLM relevance judgments with a human-verified subset). Raw:
    top-1 cosine similarity. Isotonic, so monotone in cosine."""
    return calibrate_isotonic("textbook_lookup", raw=max(0.0, min(1.0, cosine)))


def score_decide(*, agreeing: int, returned: int) -> StageConfidence:
    """Label (pre-pilot): the decision's `error_type` is consistent with how
    the evaluated error was constructed — an injected systematic bug must
    not be labelled `careless`, a random single-field slip must be.
    Key: self-consistency agreement on `error_type`. Recalibrate against
    the behavioural outcome (resolved within the turn budget) once pilot
    data exists — see docs/confidence_methodology.md."""
    return calibrate_binned(
        "decide", key=f"agreement={agreeing}/{returned}", raw=agreeing / returned
    )


GENERATE_FEATURES = ("attempts_used", "readability_margin", "textbook_grounded")


def generate_raw(*, attempts_used: int, exhausted: bool, max_attempts: int) -> float:
    """Gate-effort signal carried over from D84: 1.0 when the first draft
    cleared both gates, lower for each regeneration, 0.0 when every draft
    was rejected."""
    if exhausted:
        return 0.0
    if max_attempts <= 0:
        return 1.0 if attempts_used == 0 else 0.0
    return round(max(0.0, 1.0 - attempts_used / (max_attempts + 1)), 4)


def score_generate(
    *,
    attempts_used: int,
    exhausted: bool,
    max_attempts: int,
    readability_grade: float | None,
    max_grade: float,
    textbook_grounded: bool,
) -> StageConfidence:
    """Label: the accepted message passes the tutoring rubric (no answer
    leak, a guiding question rather than a telling, targets the diagnosed
    error, mathematically accurate, age-appropriate) as scored by an LLM
    judge from a different model family, with a human-rated subset for
    agreement. Platt-scaled over gate features.

    An exhausted gate loop is scored 0.0 without calibration: the message
    on screen is then a canned fallback, not this call's output, so there
    is nothing generated to be confident about."""
    raw = generate_raw(attempts_used=attempts_used, exhausted=exhausted, max_attempts=max_attempts)
    if exhausted or readability_grade is None:
        return StageConfidence(
            score=0.0,
            raw=raw,
            signal="gates_exhausted",
            method="deterministic(fallback_message)",
            calibrated=False,
        )
    features = {
        "attempts_used": float(attempts_used),
        "readability_margin": round(max(-5.0, min(10.0, max_grade - readability_grade)), 3),
        "textbook_grounded": 1.0 if textbook_grounded else 0.0,
    }
    return calibrate_platt("generate", features=features, raw=raw)
