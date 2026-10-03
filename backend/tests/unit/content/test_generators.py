"""Content generators (ARCHITECTURE.md D95): deterministic, CAS-validated,
distinct — and what they produce actually works end to end with the
engine verifier (D91) and the malrule engine (D92)."""

import pytest

from studyhelp.classification.malrules import match_malrule
from studyhelp.content.builders import line, state
from studyhelp.content.generators import GENERATORS, Template, expand_template
from studyhelp.mathexpr import parse_text
from studyhelp.schemas.step_schema import NcertRef
from studyhelp.verification.engine import EngineVerifier

_REF = NcertRef(ncert_class=7, chapter=4, chapter_title="Demo", topic="c07.demo")


def _template(generator: str, **params: object) -> Template:
    return Template(
        template_id="c07.demo",
        generator=generator,
        count=12,
        seed=11,
        ncert_ref=_REF,
        params=params,
    )


@pytest.mark.parametrize(
    "template",
    [
        _template("linear_equation_two_step"),
        _template("linear_equation_two_step", fraction_solutions=True),
        _template("simplify_linear_expression"),
    ],
)
def test_expansion_is_deterministic_distinct_and_valid(template: Template) -> None:
    first = expand_template(template)
    second = expand_template(template)
    assert [p.model_dump() for p in first] == [p.model_dump() for p in second]
    assert len({p.display_label for p in first}) == template.count
    assert [p.problem_id for p in first][:2] == ["c07.demo-001", "c07.demo-002"]


def test_unknown_generator() -> None:
    with pytest.raises(ValueError, match="unknown generator"):
        expand_template(_template("nope"))


def test_generated_equations_work_with_the_verifier_and_malrules() -> None:
    verifier = EngineVerifier("c07.demo")
    for problem in expand_template(_template("linear_equation_two_step")):
        s1, s2 = problem.step_graph
        assert (
            verifier.verify_step(state(problem), line(s1.expected_state["expr"])).matched_step_id
            == "s1_isolate_term"
        )
        assert (
            verifier.verify_step(state(problem), line(s2.expected_state["expr"])).matched_step_id
            == "s2_solve"
        )
        # The classic transposition error is caught and classified.
        start = parse_text(problem.given["start"])
        lhs, rhs = str(problem.given["start"]).split(" = ")
        constant = lhs.split(" ")[-1]
        sign = lhs.split(" ")[-2]
        wrong = f"{lhs.split(' ')[0]} = {rhs} {sign} {constant}"
        result = verifier.verify_step(state(problem), line(wrong))
        assert not result.is_valid
        match = match_malrule(
            topic="c07.demo",
            kind="equation",
            base=start,
            correct=parse_text(s1.expected_state["expr"]),
            student=parse_text(wrong),
        )
        assert match is not None and match.spec.bug_code == "ALG1-transpose-no-sign-change"


def test_generated_simplifications_accept_milestones_and_intermediates() -> None:
    verifier = EngineVerifier("c07.demo")
    for problem in expand_template(_template("simplify_linear_expression")):
        expanded, collected = problem.step_graph
        assert (
            verifier.verify_step(
                state(problem), line(collected.expected_state["expr"])
            ).matched_step_id
            == "s2_collect"
        )
        assert (
            verifier.verify_step(
                state(problem), line(expanded.expected_state["expr"])
            ).matched_step_id
            == "s1_expand"
        )


def test_registry_has_the_shared_generators() -> None:
    assert {"linear_equation_two_step", "simplify_linear_expression"} <= set(GENERATORS)
