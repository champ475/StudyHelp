"""Generic engine verifier (ARCHITECTURE.md D91): milestones by
equivalence + form, unauthored-but-valid intermediate lines, skip-ahead,
fail-closed input, and D2's passthrough on genuine undecidability."""

import pytest

from studyhelp.content.builders import line, state
from studyhelp.content.samples import (
    EVALUATE,
    FRACTION_ANSWER,
    LINEAR,
    POINT,
    ROOTS,
    SIMPLIFY,
    WORD,
)
from studyhelp.mathexpr.equivalence import Equivalence, Verdict
from studyhelp.schemas.verify import StudentStep, VerifyResult
from studyhelp.verification import registry
from studyhelp.verification.confidence import (
    NON_ADJACENT_MATCH_CONFIDENCE,
    UNDECIDED_PASSTHROUGH_CONFIDENCE,
)
from studyhelp.verification.engine import EngineVerifier

V = EngineVerifier("c07.test")


def _note(result: VerifyResult) -> str | None:
    return result.error_signal.note if result.error_signal else None


@pytest.mark.parametrize("text", ["2x = 4", "4 = 2x", "2x + 3 - 3 = 7 - 3", "x + x = 4"])
def test_first_milestone_in_any_equivalent_side_form(text: str) -> None:
    result = V.verify_step(state(LINEAR), line(text))
    assert result.is_valid and result.matched_step_id == "s1"
    assert result.confidence == 1.0
    assert result.parsed_fields is not None and "expr" in result.parsed_fields


def test_skip_ahead_to_the_answer_lands_on_the_terminal_node() -> None:
    result = V.verify_step(state(LINEAR), line("x = 2"))
    assert result.is_valid and result.matched_step_id == "s2"
    assert result.confidence == NON_ADJACENT_MATCH_CONFIDENCE
    assert _note(result) == "non_adjacent_valid_match"


def test_unauthored_valid_line_is_accepted_without_advancing() -> None:
    result = V.verify_step(state(LINEAR), line("4x + 6 = 14"))
    assert result.is_valid and result.matched_step_id is None
    assert _note(result) == "valid_intermediate_line"


def test_intermediate_line_is_checked_against_the_previous_line_not_the_start() -> None:
    accepted = state(LINEAR, accepted=["s1"], previous="2x = 4")
    assert V.verify_step(accepted, line("x = 4/2")).matched_step_id == "s2"
    result = V.verify_step(accepted, line("x = 5"))
    assert not result.is_valid
    assert result.error_signal is not None
    assert result.error_signal.nearest_matched_step_id == "s2"


@pytest.mark.parametrize("text", ["2x = 10", "x = 5", "2x = 3 + 7"])
def test_wrong_lines_are_rejected_against_the_frontier(text: str) -> None:
    result = V.verify_step(state(LINEAR), line(text))
    assert not result.is_valid
    assert result.confidence == 1.0
    signal = result.error_signal
    assert signal is not None and signal.kind == "field_mismatch"
    assert signal.nearest_matched_step_id == "s1"
    assert signal.discrepant_fields[0].expected == "2x = 4"


def test_equivalent_answer_in_wrong_form_is_not_the_milestone() -> None:
    # 14/4 is a correct transform of 2x = 7, so it's an accepted intermediate
    # line — but the problem isn't finished until it's reduced.
    result = V.verify_step(state(FRACTION_ANSWER), line("x = 14/4"))
    assert result.is_valid and result.matched_step_id is None
    assert _note(result) == "valid_intermediate_line"
    assert V.verify_step(state(FRACTION_ANSWER), line("x = 7/2")).matched_step_id == "s1"


@pytest.mark.parametrize("text", ["2x + 6", "6 + 2x", "x + x + 6"])
def test_simplification_milestone(text: str) -> None:
    result = V.verify_step(state(SIMPLIFY), line(text))
    expected = "s1" if text != "x + x + 6" else None
    assert result.is_valid and result.matched_step_id == expected


def test_uncollected_simplification_is_only_an_intermediate_line() -> None:
    result = V.verify_step(state(SIMPLIFY), line("3x - x + 6"))
    assert result.is_valid and result.matched_step_id is None
    assert not V.verify_step(state(SIMPLIFY), line("2x + 5")).is_valid


def test_numeric_answer_in_wrong_form_is_rejected_with_a_form_note() -> None:
    result = V.verify_step(state(EVALUATE), line("14/16"))
    assert not result.is_valid
    assert _note(result) == "form:reduced_fraction"
    assert V.verify_step(state(EVALUATE), line("7/8")).matched_step_id == "s1"
    assert not V.verify_step(state(EVALUATE), line("7/9")).is_valid


def test_tuple_and_set_answers() -> None:
    assert V.verify_step(state(POINT), line("(3, -4)")).matched_step_id == "s1"
    assert not V.verify_step(state(POINT), line("(-4, 3)")).is_valid
    assert V.verify_step(state(ROOTS), line("{-2, 2}")).matched_step_id == "s1"
    assert not V.verify_step(state(ROOTS), line("{2}")).is_valid


def test_choice_answer_uses_text() -> None:
    text = StudentStep(step_type="choice", fields={"text": "  Obtuse "})
    assert V.verify_step(state(WORD), text).matched_step_id == "s1"
    wrong = StudentStep(step_type="choice", fields={"text": "acute"})
    assert not V.verify_step(state(WORD), wrong).is_valid


@pytest.mark.parametrize(
    "fields",
    [
        {"text": "2x = 4"},  # free text is never parsed for a math node (D12/D87)
        {"mathjson": ["Error", "'missing'"]},
        {"mathjson": ["Power", 9, ["Power", 9, 9]]},
        {},
    ],
)
def test_malformed_input_fails_closed(fields: dict[str, object]) -> None:
    result = V.verify_step(state(LINEAR), StudentStep(step_type="x", fields=fields))
    assert not result.is_valid
    assert result.error_signal is not None and result.error_signal.kind == "malformed"


def test_band_whitelist_rejects_heads_above_the_problem_class() -> None:
    from studyhelp.mathexpr import parse_text
    from studyhelp.mathexpr.to_mathjson import to_mathjson

    trig = StudentStep(step_type="x", fields={"mathjson": to_mathjson(parse_text("sin(x) = 1"))})
    result = V.verify_step(state(LINEAR), trig)  # Class 7 problem
    assert result.error_signal is not None and result.error_signal.kind == "malformed"


def test_undecidable_maths_passes_through(monkeypatch: pytest.MonkeyPatch) -> None:
    from studyhelp.verification.engine import matching, verifier

    real_compare = matching.compare

    def undecided_compare(value, node):  # type: ignore[no-untyped-def]
        match = real_compare(value, node)
        return matching.NodeMatch(match.node, "undecided", "undecided:test")

    monkeypatch.setattr(verifier, "compare", undecided_compare)
    monkeypatch.setattr(
        verifier,
        "is_valid_transform",
        lambda value, base, **_: Equivalence(Verdict.UNDECIDED, "undecided:test"),
    )
    result = V.verify_step(state(LINEAR), line("2x = 10"))
    assert result.is_valid
    assert result.confidence == UNDECIDED_PASSTHROUGH_CONFIDENCE
    assert _note(result) == "low_confidence_passthrough"


def test_finished_problem_has_no_reachable_step() -> None:
    result = V.verify_step(state(LINEAR, accepted=["s1", "s2"]), line("x = 2"))
    assert not result.is_valid
    assert result.error_signal is not None and result.error_signal.note == "no reachable next step"


def test_unregistered_topic_gets_the_engine_verifier() -> None:
    assert isinstance(registry.get("c08.algebra_play"), EngineVerifier)
    assert not isinstance(registry.get("fractions_addition"), EngineVerifier)


def test_numeric_answer_must_be_a_number_not_the_question_retyped() -> None:
    """D97, found live: `sin 30° + cos 60°` (the question itself) is
    equivalent to the answer 1 but isn't an answer."""
    from studyhelp.content.builders import node, problem

    trig = problem(
        "trig-1",
        [node("s1", "numeric_value", "1", [])],
        {"expr": "1"},
        student_class=10,
    )
    retyped = V.verify_step(state(trig), line("sin(30°) + cos(60°)"))
    assert not retyped.is_valid
    assert _note(retyped) == "form:number"
    assert V.verify_step(state(trig), line("1")).matched_step_id == "s1"
    assert V.verify_step(state(trig), line("2/2")).matched_step_id == "s1"
