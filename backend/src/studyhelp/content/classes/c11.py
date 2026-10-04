"""Class 11 — NCERT Mathematics (rationalised, 2023-24; book code kemh1),
14 chapters (ARCHITECTURE.md D99/D105). Old edition, keyed
`ncert.c11.mathematics.2023` (plan flaw 27).

Treatment audit: every chapter is `full_step` with answer-by-result where
the notation itself (d/dx, lim, ⁿCᵣ, ∪) has no step kind yet (TODO #4):
the student types the derivative, the limit's value, the count, the set.
There are no proof chapters in the rationalised book (Mathematical
Reasoning was removed)."""

from studyhelp.content.spec import Chapter, ClassSpec, Malrule, Misconception, Template, Topic

_SHARED = "Shared algebra malrule library (ARCHITECTURE.md D92)."

_WORKING_ANSWER = {
    "working": "Write a working line (the formula with the numbers put in).",
    "answer": "Type the answer.",
}

SPEC = ClassSpec(
    ncert_class=11,
    edition_id="ncert.c11.mathematics.2023",
    book_title="Mathematics (Class 11, rationalised)",
    book_codes=("kemh1",),
    first_session="2023-24",
    citation_prefix="NCERT Mathematics Class 11",
    chapters=(
        Chapter(1, "Sets", "full_step", "kemh101.pdf"),
        Chapter(2, "Relations and Functions", "full_step", "kemh102.pdf"),
        Chapter(3, "Trigonometric Functions", "full_step", "kemh103.pdf"),
        Chapter(4, "Complex Numbers and Quadratic Equations", "full_step", "kemh104.pdf"),
        Chapter(5, "Linear Inequalities", "full_step", "kemh105.pdf"),
        Chapter(6, "Permutations and Combinations", "full_step", "kemh106.pdf"),
        Chapter(7, "Binomial Theorem", "full_step", "kemh107.pdf"),
        Chapter(8, "Sequences and Series", "full_step", "kemh108.pdf"),
        Chapter(9, "Straight Lines", "full_step", "kemh109.pdf"),
        Chapter(10, "Conic Sections", "full_step", "kemh110.pdf"),
        Chapter(11, "Introduction to Three Dimensional Geometry", "full_step", "kemh111.pdf"),
        Chapter(
            12,
            "Limits and Derivatives",
            "full_step",
            "kemh112.pdf",
            "Answered by the value / derivative; lim and d/dx notation has no step kind yet (TODO #4).",
        ),
        Chapter(13, "Statistics", "full_step", "kemh113.pdf"),
        Chapter(14, "Probability", "full_step", "kemh114.pdf"),
    ),
    topics=(
        Topic(
            slug="sets",
            title="Set operations and counting subsets",
            chapter=1,
            step_types={
                **_WORKING_ANSWER,
                "answer": "Type the set, like {1, 2, 3}, or the number.",
            },
            templates=(
                Template("set_operation", 8, 1401, {}, "operations"),
                Template("count_subsets_products", 4, 1402, {}, "count"),
            ),
            misconceptions=(
                Misconception(
                    "union_intersection_swapped",
                    "answer",
                    "Union and intersection are swapped: A ∪ B is taken as the common elements.",
                    "Union collects everything in either set; intersection keeps only what both share.",
                    "Is 1 in A ∪ B if it is only in A?",
                    "Yes.",
                ),
                Misconception(
                    "subsets_2n_minus",
                    "answer",
                    "The number of subsets is taken as n or 2n, or the empty set and the set itself are left out.",
                    "List the subsets of {a, b}: ∅, {a}, {b}, {a, b} — four of them.",
                    "How many subsets does {a, b} have?",
                    "Four.",
                ),
            ),
            prerequisites=("c09.propositions",),
        ),
        Topic(
            slug="functions",
            title="Cartesian products and function values",
            chapter=2,
            step_types=_WORKING_ANSWER,
            templates=(Template("function_value", 6, 1411, {}),),
            misconceptions=(
                Misconception(
                    "negative_square",
                    "working",
                    "A negative input is squared without brackets, so (−3)² is taken as −9.",
                    "Put the input in brackets before squaring.",
                    "What is (−3) × (−3)?",
                    "9.",
                ),
            ),
            prerequisites=("c09.linear_polynomials",),
        ),
        Topic(
            slug="trigonometric_functions",
            title="Radian measure and compound angles",
            chapter=3,
            step_types={
                **_WORKING_ANSWER,
                "answer": "Type the answer (in terms of π where asked).",
            },
            templates=(
                Template("degrees_to_radians", 6, 1421, {}, "radians"),
                Template("compound_angle", 6, 1422, {}, "compound"),
            ),
            misconceptions=(
                Misconception(
                    "radian_factor_inverted",
                    "working",
                    "Degrees are multiplied by 180/π instead of π/180 to get radians.",
                    "Check with 180°: it must come out as π.",
                    "What should 180° be in radians?",
                    "π.",
                ),
                Misconception(
                    "sin_of_sum_linear",
                    "answer",
                    "sin(A + B) is taken as sin A + sin B.",
                    "Test with A = B = 45°: is sin 90° equal to sin 45° + sin 45°?",
                    "Is 1 equal to √2?",
                    "No.",
                ),
            ),
            prerequisites=("c10.trigonometry",),
        ),
        Topic(
            slug="complex_numbers",
            title="Complex numbers and quadratics with complex roots",
            chapter=4,
            step_types={
                **_WORKING_ANSWER,
                "answer": "Write the answer as a + bi (or the roots x = …, x = …).",
            },
            templates=(
                Template("complex_arithmetic", 9, 1431, {}, "arithmetic"),
                Template("complex_quadratic", 4, 1432, {}, "quadratic"),
            ),
            misconceptions=(
                Misconception(
                    "i_squared_positive",
                    "answer",
                    "i² is taken as +1 (or the i² term is dropped) when multiplying out.",
                    "i is defined by i² = −1: replace every i² with −1.",
                    "What is i × i?",
                    "−1.",
                ),
                Misconception(
                    "divide_without_conjugate",
                    "answer",
                    "A complex quotient is divided part by part ((a + bi)/(c + di) = a/c + (b/d)i).",
                    "Multiply the top and bottom by the conjugate of the bottom to make it real.",
                    "What do you multiply 1 − i by to get a real number?",
                    "1 + i.",
                ),
            ),
            prerequisites=("c10.quadratic_equations",),
        ),
        Topic(
            slug="linear_inequalities",
            title="Solving linear inequalities",
            chapter=5,
            step_types={
                "working": "Write the next line of your working.",
                "answer": "Write x < …, x ≥ …, and so on.",
            },
            templates=(Template("linear_inequality", 8, 1441, {}),),
            misconceptions=(
                Misconception(
                    "no_flip_negative",
                    "answer",
                    "Dividing by a negative number leaves the inequality sign as it was.",
                    "Test a value: does it satisfy the original inequality?",
                    "Is −3 < −2 still true after multiplying both by −1?",
                    "No — 3 > 2.",
                    "Tsamir & Bazzini (2004), IJMEST 35(6).",
                ),
            ),
            malrules=(
                Malrule(
                    "no_flip", "inequality_no_flip", ("inequality",), "no_flip_negative", _SHARED
                ),
            ),
            prerequisites=("c08.linear_equations",),
        ),
        Topic(
            slug="permutations_combinations",
            title="Permutations and combinations",
            chapter=6,
            step_types=_WORKING_ANSWER,
            templates=(Template("permutation_combination", 10, 1451, {}),),
            misconceptions=(
                Misconception(
                    "order_confusion",
                    "working",
                    "Order is counted when it doesn't matter (a committee counted as an arrangement), or the other way round.",
                    "Ask whether swapping two chosen people gives a different outcome.",
                    "Is the committee {Asha, Ravi} different from {Ravi, Asha}?",
                    "No — so order doesn't matter.",
                ),
                Misconception(
                    "repeats_not_divided",
                    "working",
                    "Repeated letters aren't divided out, so identical arrangements are counted several times.",
                    "Swapping two identical letters gives the same word: divide by the arrangements of the repeats.",
                    "How many ways can the two P's in APPLE be swapped?",
                    "2!, and they all look the same.",
                ),
            ),
            prerequisites=("c09.probability",),
        ),
        Topic(
            slug="binomial_theorem",
            title="Binomial coefficients",
            chapter=7,
            step_types=_WORKING_ANSWER,
            templates=(Template("binomial_coefficient", 6, 1461, {}),),
            misconceptions=(
                Misconception(
                    "power_of_constant_dropped",
                    "working",
                    "The constant term's power (a^(n−k)) or its sign is left out of the coefficient.",
                    "Write the general term in full: C(n, k) x^k a^(n−k).",
                    "In (x − 2)⁴, what is the term with x³?",
                    "4 × x³ × (−2).",
                ),
            ),
            prerequisites=("c11.permutations_combinations",),
        ),
        Topic(
            slug="sequences_series",
            title="Geometric progressions",
            chapter=8,
            step_types=_WORKING_ANSWER,
            templates=(
                Template("gp_sum", 6, 1471, {}, "sum"),
                Template("progression_term", 4, 1472, {"kinds": ["gp_term"]}, "term"),
            ),
            misconceptions=(
                Misconception(
                    "gp_as_ap",
                    "working",
                    "A geometric progression is summed with the arithmetic formula.",
                    "Check how the terms change: by adding the same amount or multiplying by the same factor?",
                    "In 2, 6, 18, … do we add or multiply to get the next term?",
                    "Multiply by 3.",
                ),
            ),
            prerequisites=("c09.sequences",),
        ),
        Topic(
            slug="straight_lines",
            title="Equations of lines and distance from a line",
            chapter=9,
            step_types={**_WORKING_ANSWER, "answer": "Write y = mx + c, or the distance."},
            templates=(
                Template("line_point_slope", 6, 1481, {}, "point_slope"),
                Template("point_line_distance", 6, 1482, {}, "distance"),
            ),
            misconceptions=(
                Misconception(
                    "point_slope_sign",
                    "working",
                    "The point's coordinates are added instead of subtracted in y − y₁ = m(x − x₁).",
                    "Check the line passes through the given point by substituting it.",
                    "Does your equation hold at the given point?",
                    "It should — let me check.",
                ),
                Misconception(
                    "distance_no_abs",
                    "answer",
                    "The absolute value in the distance formula is dropped, giving a negative distance.",
                    "A distance can't be negative.",
                    "Can a length be −2?",
                    "No.",
                ),
            ),
            prerequisites=("c09.linear_two_variables",),
        ),
        Topic(
            slug="conic_sections",
            title="Circles and parabolas",
            chapter=10,
            step_types={"answer": "Type the point as (x, y), or the length."},
            templates=(Template("conic_features", 8, 1491, {}),),
            misconceptions=(
                Misconception(
                    "centre_sign",
                    "answer",
                    "The centre of x² + y² + 2gx + 2fy + c = 0 is read as (g, f) instead of (−g, −f).",
                    "Complete the square: (x − h)² means the centre's x is +h.",
                    "In (x − 3)², what is the centre's x-coordinate?",
                    "3.",
                ),
            ),
            prerequisites=("c09.coordinates",),
        ),
        Topic(
            slug="three_d_geometry",
            title="Distance in three dimensions",
            chapter=11,
            step_types=_WORKING_ANSWER,
            templates=(Template("distance_3d", 6, 1501, {}),),
            misconceptions=(
                Misconception(
                    "missing_z",
                    "working",
                    "The z-coordinates are left out of the distance formula.",
                    "In space there are three directions: x, y and z.",
                    "How many differences go under the square root in 3D?",
                    "Three.",
                ),
            ),
            prerequisites=("c09.coordinates",),
        ),
        Topic(
            slug="limits_derivatives",
            title="Limits and derivatives",
            chapter=12,
            step_types={
                "answer": "Type the limit's value or the derivative — or write lim … = … / d/dx(…) = … with the ∫ lim ± keys."
            },
            templates=(
                Template("limit_value", 6, 1511, {}, "limit"),
                Template("derivative", 8, 1512, {}, "derivative"),
            ),
            misconceptions=(
                Misconception(
                    "substitute_zero_over_zero",
                    "answer",
                    "Substituting gives 0/0 and the limit is declared undefined or 0, without simplifying first.",
                    "Factor and cancel the common factor, then substitute.",
                    "What does (x² − 4)/(x − 2) simplify to?",
                    "x + 2.",
                ),
                Misconception(
                    "product_rule_as_product",
                    "answer",
                    "The derivative of a product is taken as the product of the derivatives.",
                    "Use (uv)′ = u′v + uv′; check with x · x = x².",
                    "Is the derivative of x² equal to 1 × 1?",
                    "No — it's 2x.",
                    "Orton (1983), Students' understanding of differentiation, ESM 14(3).",
                ),
                Misconception(
                    "power_rule_exponent",
                    "answer",
                    "In the power rule the exponent isn't reduced by one, or the coefficient isn't multiplied by it.",
                    "d/dx xⁿ = n xⁿ⁻¹: both bring the power down and lower it.",
                    "What is the derivative of x³?",
                    "3x².",
                ),
            ),
            prerequisites=("c11.functions",),
        ),
        Topic(
            slug="statistics",
            title="Variance",
            chapter=13,
            step_types=_WORKING_ANSWER,
            templates=(Template("variance", 6, 1521, {}),),
            misconceptions=(
                Misconception(
                    "deviations_not_squared",
                    "working",
                    "The deviations from the mean are added without squaring, so they cancel to 0.",
                    "Square each deviation before adding.",
                    "What do the plain deviations from the mean always add up to?",
                    "0.",
                ),
            ),
            prerequisites=("c10.statistics",),
        ),
        Topic(
            slug="probability",
            title="Probability of combined events",
            chapter=14,
            step_types=_WORKING_ANSWER,
            templates=(Template("probability_union", 6, 1531, {}),),
            misconceptions=(
                Misconception(
                    "union_double_count",
                    "working",
                    "P(A or B) is taken as P(A) + P(B), counting the overlap twice.",
                    "Draw a Venn diagram: the overlap is in both circles.",
                    "How many times is the overlap counted in P(A) + P(B)?",
                    "Twice.",
                ),
            ),
            prerequisites=("c10.probability", "c11.sets"),
        ),
    ),
)
