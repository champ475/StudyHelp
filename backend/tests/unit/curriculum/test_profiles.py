import pytest

from studyhelp.curriculum.profiles import band_for_class, profile_for_class
from studyhelp.mathexpr.mathjson import ALGEBRA_HEADS, ARITHMETIC_HEADS, SENIOR_HEADS


@pytest.mark.parametrize(
    ("student_class", "band"),
    [
        (5, "primary"),
        (6, "middle"),
        (8, "middle"),
        (9, "secondary"),
        (10, "secondary"),
        (11, "senior"),
        (12, "senior"),
    ],
)
def test_bands(student_class: int, band: str) -> None:
    assert band_for_class(student_class) == band


@pytest.mark.parametrize("bad", [4, 13, 0])
def test_out_of_range_class_is_rejected(bad: int) -> None:
    with pytest.raises(ValueError):
        band_for_class(bad)


def test_class_5_profile_reproduces_the_original_hardcoded_values() -> None:
    profile = profile_for_class(5)
    assert profile.readability_ceiling == 5.0
    assert profile.audience_phrase == "Class 5 student (about 10 years old)"
    assert profile.reader_phrase == "a 10-year-old"
    assert profile.technical_vocabulary == ()
    assert profile.uses_latex is False
    assert profile.allowed_math_heads == ARITHMETIC_HEADS


def test_ceiling_tracks_class_and_caps_at_10() -> None:
    assert [profile_for_class(c).readability_ceiling for c in range(5, 13)] == [
        5.0,
        6.0,
        7.0,
        8.0,
        9.0,
        10.0,
        10.0,
        10.0,
    ]


def test_vocabulary_and_notation_grow_with_band() -> None:
    middle, senior = profile_for_class(7), profile_for_class(12)
    assert "variable" in middle.technical_vocabulary
    assert "derivative" not in middle.technical_vocabulary
    assert {"derivative", "polynomial", "variable"} <= set(senior.technical_vocabulary)
    assert middle.allowed_math_heads == ALGEBRA_HEADS
    assert senior.allowed_math_heads == SENIOR_HEADS
    assert middle.uses_latex and senior.uses_latex
