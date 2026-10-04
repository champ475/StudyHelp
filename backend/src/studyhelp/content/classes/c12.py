"""Class 12 — NCERT Mathematics Parts I–II (rationalised, 2023-24; book
codes lemh1/lemh2), 13 chapters (ARCHITECTURE.md D99/D106). Part II's
chapters are numbered 1–6/7 in the book; here they follow on from Part I
(7–13). Old edition, keyed `ncert.c12.mathematics.2023`.

Treatment audit: every chapter is `full_step`, answered by result where
the notation has no step kind (d/dx, ∫, lim — TODO #4): matrices are
typed in the editor's matrix template, vectors with î ĵ k̂, indefinite
integrals as F(x) + C (the new `antiderivative` check)."""

from studyhelp.content.spec import Chapter, ClassSpec, Misconception, Template, Topic

_WORKING_ANSWER = {
    "working": "Write a working line (the formula with the numbers put in).",
    "answer": "Type the answer.",
}
_ORTON = "Orton (1983), Students' understanding of integration, ESM 14(1)."

SPEC = ClassSpec(
    ncert_class=12,
    edition_id="ncert.c12.mathematics.2023",
    book_title="Mathematics (Class 12, Parts I–II, rationalised)",
    book_codes=("lemh1", "lemh2"),
    first_session="2023-24",
    citation_prefix="NCERT Mathematics Class 12",
    chapters=(
        Chapter(1, "Relations and Functions", "full_step", "lemh101.pdf"),
        Chapter(2, "Inverse Trigonometric Functions", "full_step", "lemh102.pdf"),
        Chapter(3, "Matrices", "full_step", "lemh103.pdf"),
        Chapter(4, "Determinants", "full_step", "lemh104.pdf"),
        Chapter(5, "Continuity and Differentiability", "full_step", "lemh105.pdf"),
        Chapter(6, "Application of Derivatives", "full_step", "lemh106.pdf"),
        Chapter(7, "Integrals", "full_step", "lemh201.pdf"),
        Chapter(8, "Application of Integrals", "full_step", "lemh202.pdf"),
        Chapter(9, "Differential Equations", "full_step", "lemh203.pdf"),
        Chapter(10, "Vector Algebra", "full_step", "lemh204.pdf"),
        Chapter(11, "Three Dimensional Geometry", "full_step", "lemh205.pdf"),
        Chapter(12, "Linear Programming", "full_step", "lemh206.pdf"),
        Chapter(13, "Probability", "full_step", "lemh207.pdf"),
    ),
    topics=(
        Topic(
            slug="functions",
            title="Composition of functions",
            chapter=1,
            step_types={"answer": "Type f(g(x)), expanded."},
            templates=(Template("compose_functions", 6, 1601, {}),),
            misconceptions=(
                Misconception(
                    "composition_order",
                    "answer",
                    "f(g(x)) is worked out as g(f(x)) — the inner function is applied last.",
                    "Work from the inside out: first g, then f of the result.",
                    "In f(g(2)), which function do we apply first?",
                    "g.",
                ),
                Misconception(
                    "composition_as_product",
                    "answer",
                    "f(g(x)) is taken as the product f(x) · g(x).",
                    "Substitute the whole g(x) wherever x appears in f.",
                    "If f(x) = x², what is f(x + 1)?",
                    "(x + 1)².",
                ),
            ),
            prerequisites=("c11.functions",),
        ),
        Topic(
            slug="inverse_trigonometry",
            title="Principal values of inverse trigonometric functions",
            chapter=2,
            step_types={"answer": "Type the principal value in radians (in terms of π)."},
            templates=(Template("principal_value", 10, 1611, {}),),
            misconceptions=(
                Misconception(
                    "outside_principal_range",
                    "answer",
                    "A value outside the principal range is given (cos⁻¹(−1/2) as −π/3, or sin⁻¹(−1/2) as 7π/6).",
                    "Recall each function's principal range: sin⁻¹ and tan⁻¹ in [−π/2, π/2], cos⁻¹ in [0, π].",
                    "Which range must cos⁻¹ answers lie in?",
                    "From 0 to π.",
                ),
                Misconception(
                    "inverse_as_reciprocal",
                    "answer",
                    "sin⁻¹ x is read as 1/sin x.",
                    "sin⁻¹ x asks for the angle whose sine is x.",
                    "Which angle has sine 1/2?",
                    "π/6.",
                ),
            ),
            prerequisites=("c11.trigonometric_functions",),
        ),
        Topic(
            slug="matrices",
            title="Matrix arithmetic and inverses",
            chapter=3,
            step_types={
                "working": "Write the determinant first.",
                "answer": "Type the matrix using the matrix template.",
            },
            templates=(
                Template("matrix_arithmetic", 8, 1621, {}, "arithmetic"),
                Template("matrix_inverse", 5, 1622, {}, "inverse"),
            ),
            misconceptions=(
                Misconception(
                    "multiply_entrywise",
                    "answer",
                    "Matrices are multiplied entry by entry instead of row by column.",
                    "Each entry of AB is a row of A times a column of B, added up.",
                    "Which row and column give the top-left entry of AB?",
                    "Row 1 of A and column 1 of B.",
                ),
                Misconception(
                    "inverse_no_swap",
                    "answer",
                    "In the 2×2 inverse, the diagonal entries aren't swapped or the off-diagonal signs aren't changed.",
                    "adj A swaps a and d and negates b and c; then divide by det A.",
                    "What happens to the entries a and d in adj A?",
                    "They swap places.",
                ),
            ),
            prerequisites=("c11.functions",),
        ),
        Topic(
            slug="determinants",
            title="Determinants",
            chapter=4,
            step_types=_WORKING_ANSWER,
            templates=(Template("determinant", 8, 1631, {}),),
            misconceptions=(
                Misconception(
                    "cofactor_sign",
                    "working",
                    "The middle term of a 3×3 expansion is added instead of subtracted (the sign pattern + − + is lost).",
                    "Write the sign pattern above the first row before expanding.",
                    "What sign goes with the middle entry of the first row?",
                    "Minus.",
                ),
                Misconception(
                    "diagonal_sum",
                    "working",
                    "The determinant of a 2×2 matrix is computed as ad + bc.",
                    "It's the product of the main diagonal minus the product of the other diagonal.",
                    "For [[2, 1], [3, 4]], what is 2 × 4 − 1 × 3?",
                    "5.",
                ),
            ),
            prerequisites=("c12.matrices",),
        ),
        Topic(
            slug="differentiability",
            title="Chain rule",
            chapter=5,
            step_types={"answer": "Type the derivative (or d/dx(…) = … with the ∫ lim ± keys)."},
            templates=(Template("chain_rule", 8, 1641, {}),),
            misconceptions=(
                Misconception(
                    "chain_rule_dropped",
                    "answer",
                    "The derivative of the inner function is left out (d/dx sin(3x) taken as cos(3x)).",
                    "Multiply by the derivative of what's inside.",
                    "What is the derivative of 3x?",
                    "3, so the answer is 3cos(3x).",
                    _ORTON,
                ),
            ),
            prerequisites=("c11.limits_derivatives",),
        ),
        Topic(
            slug="derivative_applications",
            title="Tangents, extrema and rates of change",
            chapter=6,
            step_types=_WORKING_ANSWER,
            templates=(Template("derivative_application", 8, 1651, {}),),
            misconceptions=(
                Misconception(
                    "extremum_at_x",
                    "answer",
                    "The x-value where the extremum occurs is given instead of the extreme value of f.",
                    "f′(x) = 0 tells us *where*; substitute it back into f to get the value.",
                    "After finding x where f′(x) = 0, what do we still need?",
                    "f at that x.",
                ),
            ),
            prerequisites=("c12.differentiability",),
        ),
        Topic(
            slug="integrals",
            title="Indefinite and definite integrals",
            chapter=7,
            step_types={
                "working": "Write the antiderivative evaluated at the limits.",
                "answer": "Type the integral (+ C for an indefinite one); the ∫ lim ± keys let you write ∫ … dx = … with the limits in boxes.",
            },
            templates=(
                Template("indefinite_integral", 10, 1661, {}, "indefinite"),
                Template("definite_integral", 6, 1662, {}, "definite"),
            ),
            misconceptions=(
                Misconception(
                    "forgot_constant",
                    "answer",
                    "The arbitrary constant + C is left off an indefinite integral.",
                    "Every function F(x) + C has the same derivative, so the family needs + C.",
                    "Do x² and x² + 5 have the same derivative?",
                    "Yes.",
                    _ORTON,
                ),
                Misconception(
                    "power_rule_reversed",
                    "answer",
                    "The integral of xⁿ is taken as n xⁿ⁻¹ (differentiating instead of integrating) or the power isn't divided by n + 1.",
                    "Check by differentiating your answer: do you get back the integrand?",
                    "What is the derivative of x³/3?",
                    "x².",
                    _ORTON,
                ),
            ),
            prerequisites=("c12.differentiability",),
        ),
        Topic(
            slug="integral_applications",
            title="Area under a curve",
            chapter=8,
            step_types={
                "working": "Write the antiderivative evaluated at the limits.",
                "answer": "Type the area.",
            },
            templates=(Template("definite_integral", 6, 1671, {"area": True}),),
            misconceptions=(
                Misconception(
                    "limits_swapped",
                    "working",
                    "The lower limit is evaluated first and the upper subtracted from it, giving the negative of the area.",
                    "It's F(upper) − F(lower).",
                    "Which value of F comes first in the subtraction?",
                    "The upper limit's.",
                ),
            ),
            prerequisites=("c12.integrals",),
        ),
        Topic(
            slug="differential_equations",
            title="Order and general solutions of differential equations",
            chapter=9,
            step_types={"answer": "Type the order, or y = … + C."},
            templates=(Template("differential_equation", 8, 1681, {}),),
            misconceptions=(
                Misconception(
                    "order_as_degree",
                    "answer",
                    "The order is read off the power of a derivative (the degree) instead of the highest derivative.",
                    "Order = the highest derivative that appears; degree = its power.",
                    "What is the highest derivative in (dy/dx)³ + y = x?",
                    "dy/dx, so the order is 1.",
                ),
            ),
            prerequisites=("c12.integrals",),
        ),
        Topic(
            slug="vectors",
            title="Vectors: magnitude, dot and cross products",
            chapter=10,
            step_types={
                "working": "Write a working line.",
                "answer": "Type the answer (a vector using î, ĵ, k̂, or a number).",
            },
            templates=(Template("vector_operation", 12, 1691, {}),),
            misconceptions=(
                Misconception(
                    "dot_as_vector",
                    "answer",
                    "The dot product is given as a vector (component-wise products) instead of their sum.",
                    "a · b is a number: multiply matching components and add.",
                    "Is a · b a vector or a number?",
                    "A number.",
                ),
                Misconception(
                    "cross_sign",
                    "answer",
                    "The middle (ĵ) component of a × b is given without its minus sign.",
                    "Expand the determinant with the sign pattern + − +.",
                    "Which sign goes with ĵ?",
                    "Minus.",
                ),
            ),
            prerequisites=("c11.three_d_geometry",),
        ),
        Topic(
            slug="three_d_geometry",
            title="Angle between lines in space",
            chapter=11,
            step_types={"answer": "Type cos θ."},
            templates=(Template("angle_between_lines", 6, 1701, {}),),
            misconceptions=(
                Misconception(
                    "forgot_normalising",
                    "answer",
                    "The dot product of the direction ratios is given as cos θ without dividing by the magnitudes.",
                    "cos θ = (a · b) / (|a| |b|).",
                    "What must the dot product be divided by?",
                    "The product of the lengths.",
                ),
            ),
            prerequisites=("c12.vectors",),
        ),
        Topic(
            slug="linear_programming",
            title="Optimising at corner points",
            chapter=12,
            step_types={"answer": "Type the optimal value of Z."},
            templates=(Template("lpp_corner", 6, 1711, {}),),
            misconceptions=(
                Misconception(
                    "corner_not_checked",
                    "answer",
                    "Z is evaluated at only one or two corners, or the optimum is taken at the largest coordinates.",
                    "Evaluate Z at every corner point and compare.",
                    "How many corner points must we check?",
                    "All of them.",
                ),
            ),
            prerequisites=("c11.linear_inequalities",),
        ),
        Topic(
            slug="probability",
            title="Conditional probability and Bayes' theorem",
            chapter=13,
            step_types=_WORKING_ANSWER,
            templates=(Template("conditional_probability", 8, 1721, {}),),
            misconceptions=(
                Misconception(
                    "conditional_reversed",
                    "working",
                    "P(A | B) is computed as P(A and B)/P(A) — conditioning on the wrong event.",
                    "Given B means B is the new whole: divide by P(B).",
                    "In P(A | B), which event do we know has happened?",
                    "B.",
                ),
            ),
            prerequisites=("c11.probability",),
        ),
    ),
)
