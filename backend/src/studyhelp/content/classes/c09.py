"""Class 9 — NCERT Ganita Manjari Part 1 (Ch 1–8, April 2026) and Part 2
(Ch 9–14, September 2026) (ARCHITECTURE.md D99/D103). Part 2 continues the
chapter numbering itself (its first chapter is 9).

Treatment audit: procedural chapters are `full_step`. Circles and
Quadrilaterals are `structured_proof` (two-column statement + reason
proofs, D102) alongside their numeric exercises. Recognition chapters are
`answer_check`: Propositions and their Converses (logic, no procedure)
and The World of Algorithms (the algorithm is run on paper; the result is
checked)."""

from typing import Any

from studyhelp.content.spec import Chapter, ClassSpec, Malrule, Misconception, Template, Topic

_SHARED = "Shared algebra malrule library (ARCHITECTURE.md D92)."
_MATZ = "Matz (1982), Towards a process model for high school algebra errors."

_PROOF_STEP = {"proof_step": "Write the next statement and choose its reason."}

_QUAD_REASONS = [
    "Given",
    "Alternate angles",
    "Corresponding angles",
    "Common side",
    "Opposite sides of a parallelogram",
    "Each is 90°",
    "Vertically opposite angles",
    "SSS",
    "SAS",
    "ASA",
    "RHS",
    "CPCT",
]
_CIRCLE_REASONS = [
    "Given",
    "Radii of the same circle",
    "Common side",
    "Each is 90°",
    "Vertically opposite angles",
    "SSS",
    "SAS",
    "ASA",
    "RHS",
    "CPCT",
]

_PARALLELOGRAM_POINTS: list[dict[str, Any]] = [
    {"label": "A", "x": 0, "y": 0},
    {"label": "B", "x": 4, "y": 0},
    {"label": "C", "x": 5, "y": 3},
    {"label": "D", "x": 1, "y": 3},
]
_PARALLELOGRAM = {
    "points": _PARALLELOGRAM_POINTS,
    "segments": [["A", "B"], ["B", "C"], ["C", "D"], ["D", "A"], ["A", "C"]],
}
_ABC_CDA = [
    {"id": "s1", "statement": "∠BAC = ∠DCA", "reasons": ["Alternate angles"]},
    {"id": "s2", "statement": "∠BCA = ∠DAC", "reasons": ["Alternate angles"]},
    {"id": "s3", "statement": "AC = CA", "reasons": ["Common side"]},
    {"id": "s4", "statement": "△ABC ≅ △CDA", "reasons": ["ASA"], "after": ["s1", "s2", "s3"]},
]

_QUAD_PROOFS: list[dict[str, Any]] = [
    {
        "q": "ABCD is a parallelogram and AC is a diagonal. Prove that △ABC ≅ △CDA.",
        "facts": ["AB ∥ DC", "AD ∥ BC"],
        "figure": _PARALLELOGRAM,
        "steps": _ABC_CDA,
    },
    {
        "q": "ABCD is a parallelogram and AC is a diagonal. Prove that its opposite sides AB and CD are equal.",
        "facts": ["AB ∥ DC", "AD ∥ BC"],
        "figure": _PARALLELOGRAM,
        "steps": [
            *_ABC_CDA,
            {"id": "s5", "statement": "AB = CD", "reasons": ["CPCT"], "after": ["s4"]},
        ],
    },
    {
        "q": "The diagonals AC and BD of parallelogram ABCD meet at O. Prove that OA = OC.",
        "facts": ["AB ∥ DC", "AD ∥ BC"],
        "figure": {
            "points": [*_PARALLELOGRAM_POINTS, {"label": "O", "x": 2.5, "y": 1.5}],
            "segments": [["A", "B"], ["B", "C"], ["C", "D"], ["D", "A"], ["A", "C"], ["B", "D"]],
        },
        "steps": [
            {"id": "s1", "statement": "∠OAB = ∠OCD", "reasons": ["Alternate angles"]},
            {"id": "s2", "statement": "∠OBA = ∠ODC", "reasons": ["Alternate angles"]},
            {"id": "s3", "statement": "AB = CD", "reasons": ["Opposite sides of a parallelogram"]},
            {
                "id": "s4",
                "statement": "△AOB ≅ △COD",
                "reasons": ["ASA"],
                "after": ["s1", "s2", "s3"],
            },
            {"id": "s5", "statement": "OA = OC", "reasons": ["CPCT"], "after": ["s4"]},
        ],
    },
    {
        "q": "ABCD is a rectangle. Prove that its diagonals are equal: AC = BD.",
        "facts": ["∠ABC = 90°", "∠BAD = 90°", "AD = BC"],
        "figure": {
            "points": [
                {"label": "A", "x": 0, "y": 0},
                {"label": "B", "x": 5, "y": 0},
                {"label": "C", "x": 5, "y": 3},
                {"label": "D", "x": 0, "y": 3},
            ],
            "segments": [["A", "B"], ["B", "C"], ["C", "D"], ["D", "A"], ["A", "C"], ["B", "D"]],
        },
        "steps": [
            {"id": "s1", "statement": "AB = BA", "reasons": ["Common side"]},
            {"id": "s2", "statement": "∠ABC = ∠BAD", "reasons": ["Each is 90°"]},
            {
                "id": "s3",
                "statement": "BC = AD",
                "reasons": ["Given", "Opposite sides of a parallelogram"],
            },
            {
                "id": "s4",
                "statement": "△ABC ≅ △BAD",
                "reasons": ["SAS"],
                "after": ["s1", "s2", "s3"],
            },
            {"id": "s5", "statement": "AC = BD", "reasons": ["CPCT"], "after": ["s4"]},
        ],
    },
]

_CHORD = {
    "points": [
        {"label": "O", "x": 0, "y": 0},
        {"label": "A", "x": -4, "y": -3},
        {"label": "B", "x": 4, "y": -3},
        {"label": "M", "x": 0, "y": -3},
    ],
    "segments": [["A", "B"], ["O", "A"], ["O", "B"], ["O", "M"]],
    "circles": [{"center": "O", "through": "A"}],
}
_CIRCLE_PROOFS: list[dict[str, Any]] = [
    {
        "q": "O is the centre of a circle, AB is a chord and OM ⊥ AB. Prove that the perpendicular bisects the chord: AM = BM.",
        "facts": ["OM ⊥ AB"],
        "figure": _CHORD,
        "steps": [
            {"id": "s1", "statement": "OA = OB", "reasons": ["Radii of the same circle"]},
            {"id": "s2", "statement": "OM = OM", "reasons": ["Common side"]},
            {"id": "s3", "statement": "∠OMA = ∠OMB", "reasons": ["Each is 90°"]},
            {
                "id": "s4",
                "statement": "△OMA ≅ △OMB",
                "reasons": ["RHS"],
                "after": ["s1", "s2", "s3"],
            },
            {"id": "s5", "statement": "AM = BM", "reasons": ["CPCT"], "after": ["s4"]},
        ],
    },
    {
        "q": "AB and CD are equal chords of a circle with centre O. Prove that they subtend equal angles at the centre: ∠AOB = ∠COD.",
        "facts": ["AB = CD"],
        "figure": {
            "points": [
                {"label": "O", "x": 0, "y": 0},
                {"label": "A", "x": 5, "y": 0},
                {"label": "B", "x": 3, "y": 4},
                {"label": "C", "x": -3, "y": 4},
                {"label": "D", "x": -5, "y": 0},
            ],
            "segments": [["A", "B"], ["C", "D"], ["O", "A"], ["O", "B"], ["O", "C"], ["O", "D"]],
            "circles": [{"center": "O", "through": "A"}],
        },
        "steps": [
            {"id": "s1", "statement": "OA = OC", "reasons": ["Radii of the same circle"]},
            {"id": "s2", "statement": "OB = OD", "reasons": ["Radii of the same circle"]},
            {"id": "s3", "statement": "AB = CD", "reasons": ["Given"]},
            {
                "id": "s4",
                "statement": "△AOB ≅ △COD",
                "reasons": ["SSS"],
                "after": ["s1", "s2", "s3"],
            },
            {"id": "s5", "statement": "∠AOB = ∠COD", "reasons": ["CPCT"], "after": ["s4"]},
        ],
    },
    {
        "q": "M is the midpoint of chord AB of a circle with centre O. Prove that △OAM ≅ △OBM.",
        "facts": ["AM = BM"],
        "figure": _CHORD,
        "steps": [
            {"id": "s1", "statement": "OA = OB", "reasons": ["Radii of the same circle"]},
            {"id": "s2", "statement": "AM = BM", "reasons": ["Given"]},
            {"id": "s3", "statement": "OM = OM", "reasons": ["Common side"]},
            {
                "id": "s4",
                "statement": "△OAM ≅ △OBM",
                "reasons": ["SSS"],
                "after": ["s1", "s2", "s3"],
            },
        ],
    },
]


def _proof_misconceptions(criterion_example: str) -> tuple[Misconception, ...]:
    return (
        Misconception(
            "wrong_reason",
            "proof_step",
            "The statement is right but the reason given for it isn't the one that justifies it — often a congruence criterion mixed up (SAS for SSA, ASA for AAS) or a fact used without naming where it comes from.",
            "Ask what is actually known about this pair of sides or angles, and which rule turns that into the statement.",
            criterion_example,
            "The angle has to be between the two sides.",
            "Healy & Hoyles (2000), A study of proof conceptions in algebra, JRME 31(4); topic-authored from the NCERT chapter.",
        ),
        Misconception(
            "premise_missing",
            "proof_step",
            "The conclusion is stated before the facts it rests on have been established — the proof jumps to the answer.",
            "List what the conclusion needs (three equal parts for congruence) and check each is already written down.",
            "Before we can say the triangles are congruent, which three facts must we already have?",
            "Two angles and the side between them.",
            "Healy & Hoyles (2000), A study of proof conceptions in algebra, JRME 31(4); topic-authored from the NCERT chapter.",
        ),
        Misconception(
            "correspondence",
            "proof_step",
            "The right two triangles are named, but their vertices are matched in the wrong order, so the congruence pairs the wrong sides and angles.",
            "Match the vertices pair by pair from the equal parts: which vertex goes with which?",
            "Which vertex of the second triangle matches vertex A?",
            "The one where the equal angle is.",
            "Topic-authored from the NCERT chapter.",
        ),
    )


SPEC = ClassSpec(
    ncert_class=9,
    edition_id="ncert.c09.ganita_manjari.2026",
    book_title="Ganita Manjari (Class 9, Parts 1–2)",
    book_codes=("iemh1", "iemh2"),
    first_session="2026-27",
    citation_prefix="NCERT Ganita Manjari Class 9",
    chapters=(
        Chapter(1, "Orienting Yourself: The Use of Coordinates", "full_step", "iemh101.pdf"),
        Chapter(2, "Introduction to Linear Polynomials", "full_step", "iemh102.pdf"),
        Chapter(3, "The World of Numbers", "full_step", "iemh103.pdf"),
        Chapter(4, "Exploring Algebraic Identities", "full_step", "iemh104.pdf"),
        Chapter(
            5,
            "I'm Up and Down, and Round and Round",
            "structured_proof",
            "iemh105.pdf",
            "Circles: chord and angle theorems as two-column proofs (D102), plus numeric chord and angle exercises.",
        ),
        Chapter(6, "Measuring Space: Perimeter and Area", "full_step", "iemh106.pdf"),
        Chapter(
            7, "The Mathematics of Maybe: Introduction to Probability", "full_step", "iemh107.pdf"
        ),
        Chapter(
            8,
            "Predicting What Comes Next: Exploring Sequences and Progressions",
            "full_step",
            "iemh108.pdf",
        ),
        Chapter(9, "Propositions and their Converses", "answer_check", "iemh201.pdf"),
        Chapter(10, "How Quantities Combine: Understanding Data", "full_step", "iemh202.pdf"),
        Chapter(
            11,
            "The World of Algorithms",
            "answer_check",
            "iemh203.pdf",
            "The algorithm is carried out on paper; its result is checked.",
        ),
        Chapter(
            12,
            "Quadrilaterals",
            "structured_proof",
            "iemh204.pdf",
            "Parallelogram theorems as two-column proofs (D102), plus angle exercises.",
        ),
        Chapter(13, "Two Variables, One Line", "full_step", "iemh205.pdf"),
        Chapter(14, "Math of Space: Surface Area and Volume", "full_step", "iemh206.pdf"),
    ),
    topics=(
        Topic(
            slug="coordinates",
            title="Coordinates and the distance between two points",
            chapter=1,
            step_types={
                "working": "Write the distance formula with the coordinates put in.",
                "answer": "Type the distance (or choose the quadrant).",
            },
            templates=(
                Template("distance_between_points", 6, 1001, {}, "distance"),
                Template("distance_between_points", 4, 1002, {"surd": True}, "distance_surd"),
                Template("quadrant", 4, 1003, {}, "quadrant"),
            ),
            misconceptions=(
                Misconception(
                    "subtract_mixed_coordinates",
                    "working",
                    "An x-coordinate is subtracted from a y-coordinate (or the coordinates are added) in the distance formula.",
                    "Draw the right triangle: one leg is the change in x, the other the change in y.",
                    "How far across do we go from A to B?",
                    "The difference of the x-coordinates.",
                ),
                Misconception(
                    "forget_square_root",
                    "answer",
                    "The sum of the squares is given as the distance, without taking the square root.",
                    "The sum of squares is the square of the distance (Pythagoras), so take its root.",
                    "If the distance squared is 25, what is the distance?",
                    "5.",
                ),
            ),
            prerequisites=("c08.pythagoras",),
        ),
        Topic(
            slug="linear_polynomials",
            title="Linear polynomials: patterns, values and zeros",
            chapter=2,
            step_types={
                "working": "Write a working line.",
                "answer": "Type the answer (a value, a rule in n, or x = ...).",
            },
            templates=(
                Template("linear_pattern_rule", 6, 1011, {}, "pattern"),
                Template("evaluate_linear_polynomial", 5, 1012, {}, "value"),
                Template("zero_of_linear", 5, 1013, {}, "zero"),
            ),
            misconceptions=(
                Misconception(
                    "rule_uses_first_term",
                    "answer",
                    "The nth-term rule is written as (first term) + (difference) × n, so every term comes out one step too big.",
                    "Test the rule on n = 1: does it give the first term?",
                    "What does your rule give when n = 1?",
                    "The second term — so I subtract one difference.",
                ),
                Misconception(
                    "zero_sign_error",
                    "answer",
                    "The zero of ax + b is taken as b/a instead of −b/a.",
                    "Substitute the answer back: does p(x) become 0?",
                    "If x = b/a, what is ax + b?",
                    "2b, not 0.",
                ),
            ),
            malrules=(
                Malrule(
                    "transpose",
                    "transpose_without_sign_change",
                    ("equation",),
                    "zero_sign_error",
                    _SHARED,
                ),
            ),
            prerequisites=("c08.linear_equations",),
        ),
        Topic(
            slug="real_numbers",
            title="Rational and irrational numbers; surds",
            chapter=3,
            step_types={"answer": "Write it in simplest form (or choose)."},
            templates=(
                Template("simplify_surd", 6, 1021, {}, "surd"),
                Template(
                    "question_bank",
                    6,
                    1022,
                    {
                        "items": [
                            {
                                "q": "Is √2 rational or irrational?",
                                "a": "irrational",
                                "choices": ["rational", "irrational"],
                            },
                            {
                                "q": "Is 0.75 rational or irrational?",
                                "a": "rational",
                                "choices": ["rational", "irrational"],
                            },
                            {
                                "q": "Is √16 rational or irrational?",
                                "a": "rational",
                                "choices": ["rational", "irrational"],
                            },
                            {
                                "q": "Is π rational or irrational?",
                                "a": "irrational",
                                "choices": ["rational", "irrational"],
                            },
                            {
                                "q": "Is 0.333… (3 recurring) rational or irrational?",
                                "a": "rational",
                                "choices": ["rational", "irrational"],
                            },
                            {
                                "q": "Is √2 + 3 rational or irrational?",
                                "a": "irrational",
                                "choices": ["rational", "irrational"],
                            },
                        ]
                    },
                    "classify",
                ),
            ),
            misconceptions=(
                Misconception(
                    "root_of_non_square_rational",
                    "answer",
                    "Every square root is taken to be irrational (or every decimal rational), without checking for a perfect square or a recurring pattern.",
                    "Ask whether the number can be written as one integer over another.",
                    "Can √16 be written as a fraction?",
                    "Yes, 4/1.",
                ),
                Misconception(
                    "surd_wrong_split",
                    "answer",
                    "A surd is split using a factor that isn't a perfect square, or the root of the square factor isn't taken.",
                    "Look for the largest perfect-square factor and take its square root outside.",
                    "Which perfect square divides 72?",
                    "36.",
                ),
            ),
            prerequisites=("c08.squares_cubes",),
        ),
        Topic(
            slug="algebraic_identities",
            title="Algebraic identities and factorisation",
            chapter=4,
            step_types={
                "working": "Write a working line.",
                "answer": "Write the factorised or expanded expression.",
            },
            templates=(
                Template("factorise_quadratic", 8, 1031, {}, "factorise"),
                Template("expand_cube", 4, 1032, {}, "cube"),
            ),
            misconceptions=(
                Misconception(
                    "factor_pair_sum_product_swapped",
                    "answer",
                    "The two numbers are chosen to multiply to the x-coefficient and add to the constant (swapped).",
                    "Expand the answer back to check both the middle term and the constant.",
                    "For x² + 5x + 6, which two numbers multiply to 6 and add to 5?",
                    "2 and 3.",
                ),
                Misconception(
                    "cube_of_sum",
                    "answer",
                    "(a + b)³ is written as a³ + b³, dropping the middle terms.",
                    "Write (a + b)³ as (a + b)(a + b)(a + b) and count the terms.",
                    "Is (1 + 1)³ equal to 1³ + 1³?",
                    "No — 8, not 2.",
                ),
            ),
            malrules=(
                Malrule(
                    "cube_of_sum",
                    "square_of_sum_as_sum_of_squares",
                    ("expression",),
                    "cube_of_sum",
                    _MATZ,
                ),
            ),
            prerequisites=("c08.algebraic_products",),
        ),
        Topic(
            slug="circles",
            title="Circles: chords and angles",
            chapter=5,
            step_types={
                "working": "Write the next line, e.g. x^2 = ...",
                "answer": "Write x = ...",
            },
            templates=(
                Template("circle_half_chord", 5, 1041, {}, "chord"),
                Template("circle_angle", 7, 1042, {}, "angle"),
            ),
            misconceptions=(
                Misconception(
                    "centre_angle_equal",
                    "answer",
                    "The angle at the centre is taken to be equal to the angle at the circumference, not twice it.",
                    "Compare the two angles on a drawing: which opens wider?",
                    "Is the angle at the centre bigger or smaller than the one at the edge?",
                    "Bigger — twice as big.",
                ),
                Misconception(
                    "cyclic_equal_not_supplementary",
                    "answer",
                    "Opposite angles of a cyclic quadrilateral are taken to be equal instead of adding up to 180°.",
                    "Measure the opposite angles of a drawn cyclic quadrilateral and add them.",
                    "What do the opposite angles of a cyclic quadrilateral add up to?",
                    "180°.",
                ),
            ),
            prerequisites=("c08.pythagoras", "c07.angle_pairs"),
        ),
        Topic(
            slug="circle_proofs",
            title="Proving circle theorems",
            chapter=5,
            step_types=_PROOF_STEP,
            templates=(
                Template(
                    "proof_bank", 3, 1043, {"items": _CIRCLE_PROOFS, "reasons": _CIRCLE_REASONS}
                ),
            ),
            misconceptions=_proof_misconceptions(
                "Two sides and an angle are equal — but is the angle between those two sides?"
            ),
            prerequisites=("c07.congruence",),
        ),
        Topic(
            slug="perimeter_area",
            title="Heron's formula; circumference and area of a circle",
            chapter=6,
            step_types={
                "working": "Write a working line (e.g. s, or the formula with numbers in).",
                "answer": "Type the answer.",
            },
            templates=(
                Template("heron_area", 6, 1051, {}, "heron"),
                Template("circle_measure", 5, 1052, {}, "circle"),
            ),
            misconceptions=(
                Misconception(
                    "heron_perimeter_not_half",
                    "working",
                    "The full perimeter is used for s in Heron's formula instead of half of it.",
                    "Remember s is the semi-perimeter: half of a + b + c.",
                    "What does 'semi' mean?",
                    "Half.",
                ),
                Misconception(
                    "area_circumference_swapped",
                    "answer",
                    "The formulas πr² and 2πr are swapped.",
                    "Area is measured in square units, so r appears squared.",
                    "Which formula gives square units?",
                    "πr².",
                ),
            ),
            prerequisites=("c08.area",),
        ),
        Topic(
            slug="probability",
            title="Theoretical probability",
            chapter=7,
            step_types={
                "working": "Write favourable outcomes over total outcomes.",
                "answer": "Type the probability as a fraction in simplest form.",
            },
            templates=(Template("probability_simple", 10, 1061, {}),),
            misconceptions=(
                Misconception(
                    "unfavourable_over_total",
                    "working",
                    "The outcomes that do not count are put over the total, or favourable over unfavourable.",
                    "List every outcome and circle the ones that count.",
                    "How many of the six faces show an even number?",
                    "Three.",
                ),
                Misconception(
                    "equally_likely_assumed",
                    "working",
                    "Combined outcomes are counted as equally likely when they are not (one head with two coins taken as 1/3).",
                    "List the outcomes of each coin separately: HH, HT, TH, TT.",
                    "In how many ways can we get exactly one head?",
                    "Two: HT and TH.",
                ),
            ),
            prerequisites=("c08.percentages",),
        ),
        Topic(
            slug="sequences",
            title="Arithmetic and geometric progressions",
            chapter=8,
            step_types={
                "working": "Write the formula with the numbers put in.",
                "answer": "Type the term or the sum.",
            },
            templates=(
                Template("progression_term", 8, 1071, {"kinds": ["ap_term", "ap_sum"]}, "ap"),
                Template("progression_term", 4, 1072, {"kinds": ["gp_term"]}, "gp"),
            ),
            misconceptions=(
                Misconception(
                    "n_instead_of_n_minus_1",
                    "working",
                    "The nth term is taken as a + nd instead of a + (n − 1)d.",
                    "Check the formula on the first term: n = 1 should give a.",
                    "With n = 1, what does a + nd give?",
                    "a + d — the second term.",
                ),
            ),
            prerequisites=("c09.linear_polynomials",),
        ),
        Topic(
            slug="propositions",
            title="Propositions and their converses",
            chapter=9,
            step_types={"answer": "Choose the answer."},
            templates=(
                Template(
                    "question_bank",
                    6,
                    1081,
                    {
                        "items": [
                            {
                                "q": "Converse of 'If two sides of a triangle are equal, then the angles opposite them are equal.' Is the converse true?",
                                "a": "yes",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Converse of 'If a number is a multiple of 4, then it is even.' Is the converse true?",
                                "a": "no",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Converse of 'If a quadrilateral is a square, then its diagonals are equal.' Is the converse true?",
                                "a": "no",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Converse of 'If a triangle has a right angle, then a² + b² = c² for its sides.' Is the converse true?",
                                "a": "yes",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Converse of 'If two angles are vertically opposite, then they are equal.' Is the converse true?",
                                "a": "no",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Which is the converse of 'If P, then Q'?",
                                "a": "If Q, then P",
                                "choices": [
                                    "If Q, then P",
                                    "If not P, then not Q",
                                    "If not Q, then not P",
                                ],
                            },
                        ]
                    },
                ),
            ),
            misconceptions=(
                Misconception(
                    "converse_always_true",
                    "answer",
                    "The converse of a true statement is assumed to be true as well.",
                    "Look for one example where Q is true but P is not.",
                    "Is every even number a multiple of 4?",
                    "No — 6 isn't.",
                ),
            ),
            prerequisites=("c07.congruence",),
        ),
        Topic(
            slug="combined_data",
            title="Combining averages",
            chapter=10,
            step_types={
                "working": "Write the total over the count.",
                "answer": "Type the combined average.",
            },
            templates=(Template("combined_mean", 6, 1091, {}),),
            misconceptions=(
                Misconception(
                    "average_of_averages",
                    "working",
                    "The two group averages are averaged directly, ignoring that the groups have different sizes.",
                    "Find each group's total first, then share the grand total over everyone.",
                    "What is the total mark of section A?",
                    "Its size times its average.",
                ),
            ),
            prerequisites=("c08.data_spread",),
        ),
        Topic(
            slug="algorithms",
            title="Euclid's algorithm for the HCF",
            chapter=11,
            step_types={"answer": "Type the HCF."},
            templates=(Template("euclid_hcf", 6, 1101, {}),),
            misconceptions=(
                Misconception(
                    "stop_too_early",
                    "answer",
                    "Euclid's algorithm is stopped at the first remainder instead of continuing until the remainder is 0.",
                    "Keep dividing the previous divisor by the remainder until nothing is left over.",
                    "When do we stop Euclid's algorithm?",
                    "When the remainder is 0.",
                ),
            ),
            prerequisites=("c07.hcf_lcm",),
        ),
        Topic(
            slug="quadrilaterals",
            title="Angles of parallelograms",
            chapter=12,
            step_types={"answer": "Write x = ..."},
            templates=(Template("parallelogram_angle", 6, 1111, {}),),
            misconceptions=(
                Misconception(
                    "adjacent_equal",
                    "answer",
                    "Adjacent angles of a parallelogram are taken to be equal instead of supplementary.",
                    "Adjacent angles are co-interior angles between parallel sides.",
                    "What do co-interior angles add up to?",
                    "180°.",
                ),
            ),
            prerequisites=("c08.quadrilaterals",),
        ),
        Topic(
            slug="quadrilateral_proofs",
            title="Proving parallelogram theorems",
            chapter=12,
            step_types=_PROOF_STEP,
            templates=(
                Template("proof_bank", 4, 1112, {"items": _QUAD_PROOFS, "reasons": _QUAD_REASONS}),
            ),
            misconceptions=_proof_misconceptions(
                "Which pairs of angles do the parallel sides AB and DC give us along the diagonal?"
            ),
            prerequisites=("c07.congruence", "c07.angle_pairs"),
        ),
        Topic(
            slug="linear_two_variables",
            title="Linear equations in two variables; slope",
            chapter=13,
            step_types={
                "working": "Write the next line.",
                "answer": "Write the answer (y = mx + c, the slope, or choose).",
            },
            templates=(
                Template("slope_two_points", 5, 1121, {}, "slope"),
                Template("slope_intercept_form", 5, 1122, {}, "slope_intercept"),
                Template("point_on_line", 4, 1123, {}, "on_line"),
            ),
            misconceptions=(
                Misconception(
                    "slope_run_over_rise",
                    "working",
                    "The slope is taken as change in x over change in y.",
                    "Slope is how much you rise for each step across.",
                    "Does slope measure rise per run, or run per rise?",
                    "Rise per run.",
                ),
                Misconception(
                    "transpose_no_sign_change",
                    "working",
                    "A term is moved to the other side without changing its sign.",
                    "Do the same operation to both sides of the balance.",
                    "To remove 2x from the left, what must we do on the right?",
                    "Subtract 2x there too.",
                ),
            ),
            malrules=(
                Malrule(
                    "transpose",
                    "transpose_without_sign_change",
                    ("equation",),
                    "transpose_no_sign_change",
                    _SHARED,
                ),
            ),
            prerequisites=("c09.linear_polynomials", "c09.coordinates"),
        ),
        Topic(
            slug="surface_volume",
            title="Surface area and volume of solids",
            chapter=14,
            step_types={
                "working": "Write the formula with the numbers put in.",
                "answer": "Type the answer (in terms of π where asked).",
            },
            templates=(Template("solid_measure", 10, 1131, {}),),
            misconceptions=(
                Misconception(
                    "cone_forgot_third",
                    "working",
                    "A cone's volume is taken as πr²h, forgetting the one-third.",
                    "Three cones fill a cylinder of the same base and height.",
                    "How many cones fill one cylinder?",
                    "Three.",
                ),
                Misconception(
                    "radius_diameter",
                    "working",
                    "The diameter is used in place of the radius.",
                    "Check whether the number given is across the whole circle or from the centre.",
                    "Is the radius half the diameter or twice it?",
                    "Half.",
                ),
            ),
            prerequisites=("c08.area", "c09.perimeter_area"),
        ),
    ),
)
