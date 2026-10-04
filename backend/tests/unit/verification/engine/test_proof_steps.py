"""Structured two-column proofs (ARCHITECTURE.md D102): statement + reason
lines checked deterministically against a dependency graph."""

import pytest

from studyhelp.content.builders import problem, proof_line, proof_step
from studyhelp.dialogue.math_leakage import ProtectedMath, contains_math_leakage
from studyhelp.mathexpr import parse_text
from studyhelp.mathexpr.geometry import statements_equivalent
from studyhelp.schemas.verify import ProblemState, StudentStep
from studyhelp.verification.engine import EngineVerifier, protected_math_for_node
from studyhelp.verification.engine.validation import EngineProblemError, validate_engine_problem
from studyhelp.verification.frontier import frontier_ids

REASONS = [
    "Given",
    "Alternate angles",
    "Corresponding angles",
    "Common side",
    "SSS",
    "SAS",
    "ASA",
    "RHS",
    "CPCT",
]

# A diagonal divides a parallelogram into two congruent triangles, then
# opposite sides are equal (NCERT Class 9, Quadrilaterals).
DIAGONAL = problem(
    "c09-test-diagonal",
    [
        proof_step("s1", "∠BAC = ∠DCA", ["Alternate angles"], ["s4"]),
        proof_step("s2", "∠BCA = ∠DAC", ["Alternate angles"], ["s4"]),
        proof_step("s3", "AC = CA", ["Common side"], ["s4"]),
        proof_step("s4", "△ABC ≅ △CDA", ["ASA"], ["s5"]),
        proof_step("s5", "AB = CD", ["CPCT"], []),
    ],
    {"expr": "AB = CD"},
    student_class=9,
    topic="c09.quadrilateral_proofs",
    given={"facts": ["AB ∥ DC", "AD ∥ BC"], "reasons": REASONS},
)


def _verify(lines: list[tuple[str, str]], step: StudentStep) -> object:
    verifier = EngineVerifier("c09.quadrilateral_proofs")
    accepted: list[str] = []
    for statement, reason in lines:
        result = verifier.verify_step(
            ProblemState(problem=DIAGONAL, accepted_step_ids=accepted),
            proof_line(statement, reason),
        )
        assert result.is_valid and result.matched_step_id, (statement, result)
        accepted.append(result.matched_step_id)
    return verifier.verify_step(ProblemState(problem=DIAGONAL, accepted_step_ids=accepted), step)


def test_the_authored_proof_is_valid() -> None:
    validate_engine_problem(DIAGONAL)


def test_premises_can_come_in_any_order_and_any_naming() -> None:
    result = _verify(
        [("∠DAC = ∠BCA", "Alternate angles"), ("CA = AC", "Common side")],
        proof_line("∠ACD = ∠CAB", "Alternate angles"),
    )
    assert result.is_valid and result.matched_step_id == "s1"  # type: ignore[attr-defined]


def test_the_whole_proof_reaches_the_conclusion() -> None:
    result = _verify(
        [
            ("∠BAC = ∠DCA", "Alternate angles"),
            ("∠BCA = ∠DAC", "Alternate angles"),
            ("AC = AC", "Common side"),
            ("△CDA ≅ △ABC", "ASA"),
        ],
        proof_line("DC = BA", "CPCT"),
    )
    assert result.is_valid and result.matched_step_id == "s5"  # type: ignore[attr-defined]


def test_wrong_reason_is_caught() -> None:
    result = _verify([], proof_line("∠BAC = ∠DCA", "Corresponding angles"))
    assert not result.is_valid  # type: ignore[attr-defined]
    assert result.error_signal.note == "proof:wrong_reason"  # type: ignore[attr-defined]
    assert result.error_signal.nearest_matched_step_id == "s1"  # type: ignore[attr-defined]


def test_conclusion_before_its_premises_is_caught() -> None:
    result = _verify([("∠BAC = ∠DCA", "Alternate angles")], proof_line("△ABC ≅ △CDA", "ASA"))
    assert not result.is_valid  # type: ignore[attr-defined]
    assert result.error_signal.note == "proof:premise_missing"  # type: ignore[attr-defined]


def test_wrong_vertex_correspondence_is_caught() -> None:
    result = _verify(
        [
            ("∠BAC = ∠DCA", "Alternate angles"),
            ("∠BCA = ∠DAC", "Alternate angles"),
            ("AC = CA", "Common side"),
        ],
        proof_line("△ABC ≅ △ACD", "ASA"),
    )
    assert not result.is_valid  # type: ignore[attr-defined]
    assert result.error_signal.note == "proof:correspondence"  # type: ignore[attr-defined]


def test_restating_a_given_is_fine_and_does_not_advance() -> None:
    result = _verify([], proof_line("DC ∥ AB", "Given"))
    assert result.is_valid and result.matched_step_id is None  # type: ignore[attr-defined]
    assert result.error_signal.note == "restated_given"  # type: ignore[attr-defined]


def test_an_unplanned_statement_passes_through_never_called_wrong() -> None:
    result = _verify([], proof_line("AB = BC", "Given"))
    assert result.is_valid and result.matched_step_id is None  # type: ignore[attr-defined]
    assert result.confidence < 1.0  # type: ignore[attr-defined]


def test_a_reason_off_the_list_is_malformed() -> None:
    result = _verify([], proof_line("∠BAC = ∠DCA", "Because it looks equal"))
    assert not result.is_valid and result.error_signal.kind == "malformed"  # type: ignore[attr-defined]


def test_frontier_is_every_statement_whose_premises_are_proved() -> None:
    assert frontier_ids(DIAGONAL, []) == {"s1", "s2", "s3"}
    assert frontier_ids(DIAGONAL, ["s1", "s2", "s3"]) == {"s4"}


@pytest.mark.parametrize(
    ("a", "b", "same"),
    [
        ("AB = CD", "DC = BA", True),
        ("AB = AB", "AC = CA", False),
        ("AC = CA", "CA = AC", True),
        ("△ABC ≅ △CDA", "△BCA ≅ △DAC", True),
        ("△ABC ≅ △CDA", "△ABC ≅ △ACD", False),
        ("AB ∥ CD", "DC ∥ BA", True),
        ("AB ∥ CD", "AB ⊥ CD", False),
        ("∠A + ∠B = 180°", "180° = ∠B + ∠A", True),
        ("AB > CD", "CD < AB", True),
        ("AB > CD", "AB < CD", False),
    ],
)
def test_statement_equivalence(a: str, b: str, same: bool) -> None:
    assert statements_equivalent(parse_text(a), parse_text(b)) is same


def test_validation_rejects_a_reason_off_the_list() -> None:
    bad = DIAGONAL.model_copy(update={"given": {"facts": [], "reasons": ["Given", "SSS"]}})
    with pytest.raises(EngineProblemError, match="reasons"):
        validate_engine_problem(bad)


def test_proof_statements_leak_in_any_notation_but_the_goal_is_visible() -> None:
    s4 = DIAGONAL.node("s4")
    protected = protected_math_for_node(s4)
    assert contains_math_leakage("Is △CDA ≅ △ABC?", protected)
    assert contains_math_leakage("So triangle ABC is congruent to triangle CDA.", protected)
    assert not contains_math_leakage("Which two triangles does the diagonal make?", protected)
    assert protected_math_for_node(DIAGONAL.node("s5")) == []  # the goal is on screen
    assert ProtectedMath.from_text("AB ∥ CD").value is not None


def test_reason_is_protected_except_given() -> None:
    from studyhelp.dialogue.orchestrator import _protected_values

    assert "ASA" in _protected_values({"expr": "△ABC ≅ △CDA", "reason": "ASA"})
    assert _protected_values({"expr": "AB ∥ DC", "reason": "Given"}) == []


def test_proof_nodes_get_the_proof_input() -> None:
    from studyhelp.api.routes.problems import _input_mode

    node = DIAGONAL.node("s1")
    assert node is not None and _input_mode(node) == "proof"


def test_proof_errors_feed_the_deterministic_classifier() -> None:
    from studyhelp.classification.malrules.context import build_engine_context

    context = build_engine_context(
        ProblemState(problem=DIAGONAL),
        DIAGONAL.node("s1"),
        {"expr": "∠BAC = ∠ACD", "reason": "Corresponding angles"},
        "proof:wrong_reason",
    )
    assert context is not None and context.proof_error == "wrong_reason"
