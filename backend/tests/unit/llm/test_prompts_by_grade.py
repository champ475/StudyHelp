"""Grade-band prompts (ARCHITECTURE.md D89). Class 5's rendered prompts
must stay byte-identical to what shipped — the D86 calibration was fitted
on exactly that text — so this pins them via the module constants every
pre-scale-up caller already imports, and checks the other bands actually
differ where they should."""

import pytest

from studyhelp.curriculum.profiles import profile_for_class
from studyhelp.llm.prompts import (
    CLASSIFY_SYSTEM_PROMPT,
    DECIDE_SYSTEM_PROMPT,
    GENERATE_SYSTEM_PROMPT,
    TUTOR_PERSONA,
    classify_system_prompt,
    decide_system_prompt,
    generate_system_prompt,
    tutor_persona,
)


def test_class_5_constants_are_the_class_5_renderings() -> None:
    p5 = profile_for_class(5)
    assert tutor_persona(p5) == TUTOR_PERSONA
    assert decide_system_prompt(p5) == DECIDE_SYSTEM_PROMPT
    assert generate_system_prompt(p5) == GENERATE_SYSTEM_PROMPT
    assert classify_system_prompt(p5) == CLASSIFY_SYSTEM_PROMPT


def test_class_5_text_markers_are_preserved() -> None:
    assert "Class 5 student (about 10 years old)" in TUTOR_PERSONA
    assert "a 10-year-old reads comfortably" in TUTOR_PERSONA
    assert "Aim for roughly a Grade 5 reading level" in GENERATE_SYSTEM_PROMPT
    assert "arithmetic operation this step performs" in GENERATE_SYSTEM_PROMPT
    assert "$" not in GENERATE_SYSTEM_PROMPT  # no LaTeX rule for Class 5
    assert "Class 5 (age ~10)" in CLASSIFY_SYSTEM_PROMPT


@pytest.mark.parametrize("student_class", [6, 7, 8, 9, 10, 11, 12])
def test_upper_grades_get_their_own_audience_and_latex_rule(student_class: int) -> None:
    profile = profile_for_class(student_class)
    persona = tutor_persona(profile)
    generate = generate_system_prompt(profile)
    assert f"Class {student_class} student" in persona
    assert "Class 5" not in persona
    assert "10-year-old" not in generate
    assert f"Grade {profile.readability_ceiling:g} reading level" in generate
    assert "12. Write every piece of mathematics" in generate
    assert "$\\frac{3}{4}$" in generate
    assert "{{" not in generate
    assert "mathematical operation" in decide_system_prompt(profile)
    assert f"Class {student_class} (age ~{student_class + 5})" in classify_system_prompt(profile)
