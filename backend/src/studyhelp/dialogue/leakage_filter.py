"""Deterministic, per-turn answer-leakage filter (ARCHITECTURE.md D8):
checks a generated message against known correct/secret values from the
problem schema before it can ever reach the child. Cheap to run before any
message is sent — prompting alone ("don't reveal the answer") is not
sufficient once a dialogue runs several turns (Hazra et al. 2026,
SafeTutors).

Deliberately topic-agnostic: callers (the orchestrator, which knows the
current step_type's schema) decide which field values actually constitute
"the answer" for this step and pass them in as `protected_values` — this
module only does the string/number matching, so it never needs updating
when a new topic is added. Most protected values are numbers (a digit, a
fraction's numerator); `compare_fractions` (fractions topic) is one step
type whose answer is a symbol ("<"/">"/"=") rather than a number, and the
7 light-check topics' word-answer step types (e.g. "acute", "no") are
another — string values are matched too, on a word boundary for a
purely-alphabetic value (b) below, or by plain substring for anything else
(symbols, digit-strings) (c) below.

A purely-alphabetic protected value is matched on a WORD boundary
(`\bvalue\b`), not plain substring — found live via a full-syllabus dialogue
sweep (CLAUDE.md full-system audit): a symmetry problem whose real answer is
"no" rejected the mock provider's harmless "What do you **no**tice?" on
every single regeneration attempt, because "no" is a substring of "notice",
exhausting the gate and falling back to the generic canned message for a
message that never actually stated the answer. Plain substring containment
is still correct (and kept) for a comparison symbol like "<" — not
alphabetic, so word-boundary matching wouldn't apply cleanly, and a bare
symbol colliding with unrelated prose is far rarer than a short common word
like "no"/"a" doing so.
"""

import re
from collections.abc import Sequence
from fractions import Fraction

from studyhelp.dialogue.math_leakage import ProtectedMath, contains_math_leakage

_NUMBER_RE = re.compile(r"-?\d+")
_ANSWER_PHRASES = re.compile(r"\b(the answer is|the result is|equals|is equal to)\b", re.IGNORECASE)


def contains_leakage(
    message: str,
    protected_values: list[int | str],
    *,
    protected_math: Sequence[ProtectedMath] = (),
    visible_numbers: frozenset[Fraction] = frozenset(),
    visible_choices: Sequence[str] = (),
) -> bool:
    """True if the message either (a) uses an explicit answer-revealing
    phrase at all, regardless of the specific number that follows, (b)
    mentions one of `protected_values` as a bare number or, for a purely-
    alphabetic string value, as a whole word, (c) contains one of
    `protected_values`' non-alphabetic string values verbatim (e.g. a
    comparison symbol), or (d) — Classes 6–12, v2 — reveals one of
    `protected_math` in any notation (`dialogue/math_leakage.py`, D90).
    With `protected_math` empty (every Class 5 step) this is exactly v1.

    `visible_choices` (a `choice` node's options, on screen by design):
    a draft that names *every* option — re-reading "Is 95 prime or
    composite?" — gives nothing away, so the answer word doesn't count
    there (found by the D109 offline evaluation)."""
    if protected_math and contains_math_leakage(
        message, protected_math, visible_numbers=visible_numbers
    ):
        return True
    if _ANSWER_PHRASES.search(message):
        return True
    mentioned_numbers = {int(match) for match in _NUMBER_RE.findall(message)}
    lowered_message = message.lower()
    if visible_choices and all(
        re.search(rf"\b{re.escape(choice.lower())}\b", lowered_message)
        for choice in visible_choices
    ):
        options = {choice.lower() for choice in visible_choices}
        protected_values = [
            v for v in protected_values if not (isinstance(v, str) and v.lower() in options)
        ]
    for value in protected_values:
        if isinstance(value, int):
            if value in mentioned_numbers:
                return True
        elif value.lower() in ("yes", "no"):
            # "with no gaps" / "no need to rush" isn't an answer; a "yes"/"no"
            # that opens the message or a sentence is (D109 offline eval).
            if re.search(rf"(^|[.!?]\s+)[\"']?{value.lower()}\b", lowered_message.strip()):
                return True
        elif value.isalpha():
            if re.search(rf"\b{re.escape(value.lower())}\b", lowered_message):
                return True
        elif value.lower() in lowered_message:
            return True
    return False
