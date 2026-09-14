"""Deterministic/derived confidence scores for the `decide()` and
`generate()` dialogue stages — pipeline-transparency instrumentation, not
the leakage/readability gates themselves (those decide pass/fail; this
module scores how confidently that outcome was reached). Never LLM
self-reported: the literature survey (docs/literature_survey.md thread C)
flags self-reported LLM confidence as unreliable even for frontier models,
so both functions here derive a score from real pipeline signals instead
(see `classification/classifier.py`'s `ClassificationResult.pipeline_confidence`
docstring for the same reasoning applied to the classification stage)."""


def decide_confidence(*, repeat_count: int, turn_budget: int) -> float:
    """The weakest-grounded score in the pipeline, reported as such rather
    than dressed up as more rigorous than it is: there is no verifier-style
    ground truth for a `decide()` call the way there is for `verify_step()`.
    Used as a proxy instead — a `decide()` call made after several
    consecutive wrong attempts on the same step is, by construction,
    happening in a state where the student is more stuck, scored here as
    lower confidence-that-this-turn's-strategy-will-land than an early
    attempt. `repeat_count=1` (first attempt) scores 1.0; confidence falls
    linearly as `repeat_count` approaches `turn_budget`."""
    if turn_budget <= 0:
        return 0.0
    confidence = 1.0 - (repeat_count - 1) / turn_budget
    return round(max(0.0, min(1.0, confidence)), 4)


def generate_confidence(*, attempts_used: int, exhausted: bool, max_attempts: int) -> float:
    """Directly measures how hard the leakage/readability gates had to
    work, not a proxy: 0 regeneration attempts needed -> 1.0, each
    additional attempt lowers it, and `exhausted` (every attempt was
    rejected and a canned fallback message was shown instead — the message
    on screen isn't even this call's output) is 0.0 regardless of
    `attempts_used`, since there is no real generated content behind it."""
    if exhausted:
        return 0.0
    if max_attempts <= 0:
        return 1.0 if attempts_used == 0 else 0.0
    return round(max(0.0, 1.0 - attempts_used / (max_attempts + 1)), 4)
