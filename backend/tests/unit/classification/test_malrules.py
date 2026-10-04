"""Malrule engine (ARCHITECTURE.md D92): each shared malrule fires on the
error it models — including after the student kept simplifying — never on
a correct line, never on an unrelated slip; topic scoping for the Class 5
buggy-rule library."""

import json
from pathlib import Path

import pytest

from studyhelp.classification.classifier import classify_error
from studyhelp.classification.malrules import (
    TRANSFORMS,
    EngineErrorContext,
    MalruleSpec,
    load_malrules,
    match_malrule,
)
from studyhelp.classification.rule_matcher import _MATCHERS, match_buggy_rule
from studyhelp.mathexpr import parse_text
from studyhelp.mathexpr.values import MathValue

CASES = [
    # (kind, base, correct, student, bug_code)
    ("equation", "2x + 3 = 7", "2x = 4", "2x = 10", "ALG1-transpose-no-sign-change"),
    ("equation", "2x + 3 = 7", "2x = 4", "x = 5", "ALG1-transpose-no-sign-change"),
    ("equation", "2x + 3 = 7", "2x = 4", "x + 3 = 7/2", "ALG2-divide-one-term-only"),
    ("inequality", "-2x < 6", "x > -3", "x < -3", "ALG3-inequality-no-flip"),
    ("equation", "3(x + 2) = 12", "3x + 6 = 12", "3x + 2 = 12", "ALG4-distribute-first-term-only"),
    ("equation", "3(x + 2) = 12", "3x + 6 = 12", "3x = 10", "ALG4-distribute-first-term-only"),
    ("expression", "5 - (x + 2)", "3 - x", "5 - x + 2", "ALG5-minus-reaches-first-term-only"),
    ("expression", "(x + 3)^2", "x^2 + 6x + 9", "x^2 + 9", "ALG6-square-of-sum"),
    ("expression", "sqrt(9 + 16)", "5", "7", "ALG7-sqrt-of-sum"),
    ("expression", "1/2 + 1/3", "5/6", "2/5", "ALG8-add-fractions-across"),
    ("expression", "x^2 * x^3", "x^5", "x^6", "ALG9-exponents-multiplied"),
    ("equation", "2x = 7", "x = 7/2", "x = 2/7", "ALG10-divided-wrong-way"),
    ("equation", "x + 5 = 2", "x = -3", "x = 3", "ALG11-answer-sign-flip"),
]


def _v(text: str) -> MathValue:
    return parse_text(text)


@pytest.mark.parametrize(("kind", "base", "correct", "student", "bug_code"), CASES)
def test_each_malrule_fires_on_its_own_error(
    kind: str, base: str, correct: str, student: str, bug_code: str
) -> None:
    match = match_malrule(
        topic="c07.any", kind=kind, base=_v(base), correct=_v(correct), student=_v(student)
    )
    assert match is not None
    assert match.spec.bug_code == bug_code


@pytest.mark.parametrize(("kind", "base", "correct", "student", "bug_code"), CASES)
def test_a_correct_line_never_matches(
    kind: str, base: str, correct: str, student: str, bug_code: str
) -> None:
    assert (
        match_malrule(
            topic="c07.any", kind=kind, base=_v(base), correct=_v(correct), student=_v(correct)
        )
        is None
    )


@pytest.mark.parametrize(
    ("kind", "base", "correct", "slip"),
    [
        ("equation", "2x + 3 = 7", "2x = 4", "2x = 11"),
        ("equation", "3(x + 2) = 12", "3x + 6 = 12", "3x + 6 = 13"),
        ("expression", "(x + 3)^2", "x^2 + 6x + 9", "x^2 + 6x + 8"),
        ("expression", "1/2 + 1/3", "5/6", "4/6"),
    ],
)
def test_unrelated_slips_dont_match(kind: str, base: str, correct: str, slip: str) -> None:
    assert (
        match_malrule(
            topic="c07.any", kind=kind, base=_v(base), correct=_v(correct), student=_v(slip)
        )
        is None
    )


def test_kind_scoping() -> None:
    # The inequality malrule never fires on an equation milestone.
    assert (
        match_malrule(
            topic="t",
            kind="equation",
            base=_v("-2x = 6"),
            correct=_v("x = -3"),
            student=_v("x = 3"),
        ).spec.bug_code  # type: ignore[union-attr]
        == "ALG11-answer-sign-flip"
    )


def test_topic_specific_specs_take_precedence() -> None:
    specific = MalruleSpec(
        id="c07.topic.sign",
        bug_code="C7-SPECIFIC",
        transform="answer_sign_flip",
        topics=["c07.topic"],
        applies_to_kinds=["equation"],
        typical_mindset="x",
        citation="test",
    )
    shared = tuple(load_malrules())
    match = match_malrule(
        topic="c07.topic",
        kind="equation",
        base=_v("x + 5 = 2"),
        correct=_v("x = -3"),
        student=_v("x = 3"),
        specs=(*shared, specific),
    )
    assert match is not None and match.spec.bug_code == "C7-SPECIFIC"


def test_fixtures_load_and_name_real_transforms() -> None:
    specs = load_malrules()
    assert specs
    assert all(s.transform in TRANSFORMS for s in specs)
    assert {c[4] for c in CASES} <= {s.bug_code for s in specs}


def test_unknown_transform_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "bad.json").write_text(
        json.dumps(
            [
                {
                    "id": "x",
                    "bug_code": "X",
                    "transform": "nope",
                    "applies_to_kinds": ["equation"],
                    "typical_mindset": "x",
                    "citation": "x",
                }
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unknown transform"):
        load_malrules(tmp_path)


async def test_classifier_short_circuits_on_a_malrule_without_touching_the_db() -> None:
    context = EngineErrorContext(
        kind="equation", base=_v("2x + 3 = 7"), correct=_v("2x = 4"), student=_v("2x = 10")
    )
    result = await classify_error(
        None,  # type: ignore[arg-type]  -- the rule path never touches the DB
        None,  # type: ignore[arg-type]  -- nor the LLM
        topic="c07.simple_equations",
        step_type="equation_line",
        correct_fields={"expr": "2x = 4"},
        student_fields={"expr": "2x = 10"},
        discrepant_fields=["expr"],
        student_class=7,
        engine_context=context,
    )
    assert result.source == "rule"
    assert result.bug_code == "ALG1-transpose-no-sign-change"
    assert result.rationale
    # Calibrated from the Classes 6–12 malrule injection set (D109).
    assert result.stage_confidence is not None
    assert result.stage_confidence.signal == "rule=ALG1-transpose-no-sign-change"


# --- Class 5 buggy-rule library: topic scoping (D78 collision closed) ---------

_FIXTURES = Path(__file__).parents[3] / "src" / "studyhelp" / "seed" / "fixtures"


def test_every_matcher_topic_matches_its_fixture_topic() -> None:
    fixture_topic = {}
    for path in (_FIXTURES / "buggy_rule_library").glob("*.json"):
        for row in json.loads(path.read_text(encoding="utf-8")):
            fixture_topic[row["id"]] = row["topic"]
    bank_topic = {}
    for path in (_FIXTURES / "misconception_bank").glob("*.json"):
        for row in json.loads(path.read_text(encoding="utf-8")):
            bank_topic[row["id"]] = row["topic"]
    for spec in _MATCHERS:
        expected = fixture_topic.get(spec.buggy_rule_id) or bank_topic.get(spec.buggy_rule_id)
        assert expected is not None, spec.buggy_rule_id
        assert spec.topic == expected, spec.buggy_rule_id


def test_shared_step_type_name_no_longer_crosses_topics() -> None:
    correct = {"result_hundredths": 425}
    student = {"result_hundredths": 4250}
    assert match_buggy_rule("write_final_answer", correct, student, topic="decimals") is not None
    assert (
        match_buggy_rule("write_final_answer", correct, student, topic="subtraction_with_borrowing")
        is None
    )


def test_class8_power_of_power_malrule_is_topic_scoped() -> None:
    """(x^a)^b → x^(a+b) (D101): fires for Class 8 Power Play only."""
    args = {"kind": "expression", "base": _v("(2^3)^4"), "correct": _v("2^12")}
    match = match_malrule(topic="c08.exponents", student=_v("2^7"), **args)
    assert match is not None
    assert match.spec.bug_code == "C08-exponents-power_of_power_added"
    assert match_malrule(topic="c08.exponents", student=_v("2^12"), **args) is None
    assert match_malrule(topic="c07.any", student=_v("2^7"), **args) is None
