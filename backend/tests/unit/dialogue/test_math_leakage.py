"""Leakage filter v2 regression set (ARCHITECTURE.md D90). Two halves, as
CLAUDE.md asks of every gate: drafts that leak and MUST be caught, and
safe drafts that MUST pass (over-rejection silently degrades tutoring
into canned fallbacks — D76's lesson)."""

from fractions import Fraction

import pytest

from studyhelp.dialogue.leakage_filter import contains_leakage
from studyhelp.dialogue.math_leakage import (
    ProtectedMath,
    extract_numbers,
    latex_to_text,
    protected_math_display,
    visible_numbers_in,
)

X_EQ_7_2 = [ProtectedMath.from_text("x = 7/2", ["solved_for:x", "reduced_fraction"])]
LINE_2X_EQ_7 = [ProtectedMath.from_text("2x = 7")]
SIMPLIFIED = [ProtectedMath.from_text("2x + 6", ["collected"])]
FACTORED = [ProtectedMath.from_text("(x + 1)(x - 2)", ["factored"])]
POINT = [ProtectedMath.from_text("(3, -4)")]
X_EQ_2 = [ProtectedMath.from_text("x = 2", ["solved_for:x"])]


@pytest.mark.parametrize(
    ("protected", "draft"),
    [
        (X_EQ_7_2, "So x must be 7/2, right?"),
        (X_EQ_7_2, "You should get 3.5 at the end."),
        (X_EQ_7_2, "That gives three and a half. Check it!"),
        (X_EQ_7_2, "It works out to 3 1/2 once you divide."),
        (X_EQ_7_2, r"Divide to get $x = \frac{7}{2}$. Does that fit?"),
        (X_EQ_7_2, "Seven halves is what you are looking for."),
        (LINE_2X_EQ_7, "Next you should write 2x = 7. Can you see why?"),
        (LINE_2X_EQ_7, "Try writing 7 = 2x on the next line."),
        (LINE_2X_EQ_7, "Then x = 3.5 follows."),
        (SIMPLIFIED, "Collect the terms to get 2x + 6. What do you notice?"),
        (SIMPLIFIED, r"It simplifies to $6 + 2x$. Can you see it?"),
        (FACTORED, "It factors as (x - 2)(x + 1), see?"),
        (POINT, "The point is (3, -4). Where is that?"),
        (X_EQ_2, "Is x = 2 the value that works?"),
    ],
)
def test_leaky_drafts_are_caught(protected: list[ProtectedMath], draft: str) -> None:
    assert contains_leakage(draft, [], protected_math=protected)


@pytest.mark.parametrize(
    ("protected", "draft", "visible"),
    [
        (X_EQ_7_2, "What do you need to do to both sides to get x alone?", ()),
        (X_EQ_7_2, r"Look at $2x = 7$. What is multiplying x?", ("2x = 7",)),
        (SIMPLIFIED, "Look at 3x + 6 - x again. Which terms are alike?", ("3x + 6 - x",)),
        (FACTORED, "Can you find two numbers that multiply to give -2?", ()),
        (POINT, "Count along the x-axis first, then go up or down.", ()),
        # The answer x = 2 equals a visible coefficient; talking about the
        # coefficient is fine, stating the solved line is not.
        (X_EQ_2, "Look at the 2 in front of x. What does it do?", ("2x + 3 = 7",)),
        (X_EQ_2, "If you had 5 sweets and ate 3, how many are left?", ("2x + 3 = 7",)),
    ],
)
def test_safe_drafts_pass(
    protected: list[ProtectedMath], draft: str, visible: tuple[str, ...]
) -> None:
    assert not contains_leakage(
        draft, [], protected_math=protected, visible_numbers=visible_numbers_in(visible)
    )


def test_visible_number_still_leaks_inside_a_solved_line() -> None:
    visible = visible_numbers_in(["2x + 3 = 7"])
    assert contains_leakage("So x = 2 here.", [], protected_math=X_EQ_2, visible_numbers=visible)


def test_v1_behavior_unchanged_without_protected_math() -> None:
    assert contains_leakage("The tens digit becomes 4.", [4])
    assert not contains_leakage("Look at the tens column again.", [4])
    assert contains_leakage("So the answer is something.", [])


def test_extract_numbers_reads_every_notation() -> None:
    numbers = set(extract_numbers(r"a 7/2, b 3.5, c 3 1/2, d $\frac{7}{2}$, e two and a half"))
    assert Fraction(7, 2) in numbers
    assert Fraction(5, 2) in numbers


def test_latex_conversion() -> None:
    assert latex_to_text(r"\frac{3}{4} + \sqrt{2} \cdot x^{2}") == "((3)/(4)) + sqrt(2) * x^(2)"


def test_display_lists_the_solved_value_too() -> None:
    assert protected_math_display(X_EQ_7_2) == ["x = 7/2", "7/2"]


def test_percentages_are_read_as_fractions() -> None:
    """MathLive sends 40% as 0.4, so a percentage answer is protected as
    the fraction it denotes — and the tutor saying "40%" leaks it (D101)."""
    assert extract_numbers("That is 40% of it, or 12.5 percent.")[:2] == [
        Fraction(2, 5),
        Fraction(1, 8),
    ]
    protected = [ProtectedMath.from_text("2/5")]
    assert contains_leakage("So it's 40%, isn't it?", [], protected_math=protected)
    assert not contains_leakage("What is 40 out of 200?", [], protected_math=protected)


def test_each_number_of_a_root_set_is_protected() -> None:
    """A root set's numbers are each the answer (D104)."""
    protected = [ProtectedMath.from_text("{2, 3}")]
    assert contains_leakage("The roots are 2 and 3.", [], protected_math=protected)
    assert not contains_leakage(
        "Which factors of 6 add up to 5?",
        [],
        protected_math=protected,
        visible_numbers=visible_numbers_in(["x^2 - 5x + 6 = 0"]),
    )


def test_reduced_answer_leaks_even_when_its_value_is_visible_unreduced() -> None:
    """The question shows 10/12, whose value is 5/6; only the form tells
    restating it from answering it (D109)."""
    protected = [ProtectedMath.from_text("5/6", ["reduced_fraction"])]
    visible = visible_numbers_in(["Write 10/12 in simplest form"])
    assert contains_leakage(
        "It works out to 5/6 - check it!", [], protected_math=protected, visible_numbers=visible
    )
    assert not contains_leakage(
        "Look at 10/12 again.", [], protected_math=protected, visible_numbers=visible
    )


def test_naming_every_option_of_a_choice_is_not_a_leak() -> None:
    choices = ["prime", "composite"]
    assert not contains_leakage(
        "Read it again: is 95 prime or composite?", ["composite"], visible_choices=choices
    )
    assert contains_leakage("It's composite.", ["composite"], visible_choices=choices)


def test_yes_no_answers_leak_only_when_said_as_an_answer() -> None:
    assert contains_leakage("No, pentagons leave a gap.", ["no"])
    assert not contains_leakage("Can pentagons tile a floor with no gaps?", ["no"])
