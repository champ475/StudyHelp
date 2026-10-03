"""Small hand-written engine problems shared by the engine tests."""

from studyhelp.content.builders import node, problem

LINEAR = problem(
    "lin-1",
    [
        node("s1", "equation", "2x = 4", ["s2"]),
        node("s2", "equation", "x = 2", [], ["solved_for:x"]),
    ],
    {"expr": "x = 2"},
    start="2x + 3 = 7",
)

FRACTION_ANSWER = problem(
    "frac-1",
    [node("s1", "equation", "x = 7/2", [], ["solved_for:x", "reduced_fraction"])],
    {"expr": "x = 7/2"},
    start="2x = 7",
    student_class=6,
)

SIMPLIFY = problem(
    "simp-1",
    [node("s1", "expression", "2x + 6", [], ["collected"])],
    {"expr": "2x + 6"},
    start="3x + 6 - x",
)

EVALUATE = problem(
    "eval-1",
    [node("s1", "numeric_value", "7/8", [], ["reduced_fraction"])],
    {"expr": "7/8"},
)

POINT = problem("pt-1", [node("s1", "tuple", "(3, -4)", [])], {"expr": "(3, -4)"}, student_class=9)

ROOTS = problem(
    "roots-1", [node("s1", "set", "{2, -2}", [])], {"expr": "{2, -2}"}, student_class=10
)

WORD = problem(
    "word-1",
    [node("s1", "choice", "obtuse", [], choices=["acute", "right", "obtuse"])],
    {"answer": "obtuse"},
)
