"""Class 10 — NCERT Mathematics (rationalised, 2023-24; book codes jemh1),
14 chapters (ARCHITECTURE.md D99/D104). This is an *old* edition: a new
NCF-SE book is expected around 2027-28, so everything here is keyed to
`ncert.c10.mathematics.2023` and a new book becomes a new edition, not an
edit (plan flaw 27).

Treatment audit: every chapter is procedural (`full_step`) except Triangles
and Circles, which add `structured_proof` topics (similarity by AA,
equal tangents by RHS — D102) beside their numeric exercises."""

from typing import Any

from studyhelp.content.classes.c09 import _proof_misconceptions
from studyhelp.content.spec import Chapter, ClassSpec, Malrule, Misconception, Template, Topic

_SHARED = "Shared algebra malrule library (ARCHITECTURE.md D92)."
_MATZ = "Matz (1982), Towards a process model for high school algebra errors."
_PROOF_STEP = {"proof_step": "Write the next statement and choose its reason."}

_TRIANGLE_REASONS = [
    "Given",
    "Corresponding angles",
    "Alternate angles",
    "Common angle",
    "Vertically opposite angles",
    "AA",
    "SSS similarity",
    "SAS similarity",
    "Corresponding sides of similar triangles",
]
_TANGENT_REASONS = [
    "Given",
    "Radii of the same circle",
    "Common side",
    "Each is 90°",
    "Tangent is perpendicular to the radius",
    "SSS",
    "SAS",
    "RHS",
    "CPCT",
]

_DE_BC = {
    "points": [
        {"label": "A", "x": 2, "y": 4},
        {"label": "B", "x": 0, "y": 0},
        {"label": "C", "x": 5, "y": 0},
        {"label": "D", "x": 1, "y": 2},
        {"label": "E", "x": 3.5, "y": 2},
    ],
    "segments": [["A", "B"], ["B", "C"], ["C", "A"], ["D", "E"]],
}
_SIMILAR_PROOFS: list[dict[str, Any]] = [
    {
        "q": "In △ABC, D is on AB and E is on AC with DE ∥ BC. Prove that △ADE ~ △ABC.",
        "facts": ["DE ∥ BC"],
        "figure": _DE_BC,
        "steps": [
            {"id": "s1", "statement": "∠ADE = ∠ABC", "reasons": ["Corresponding angles"]},
            {"id": "s2", "statement": "∠AED = ∠ACB", "reasons": ["Corresponding angles"]},
            {"id": "s3", "statement": "△ADE ~ △ABC", "reasons": ["AA"], "after": ["s1", "s2"]},
        ],
    },
    {
        "q": "In △ABC, D is on AB and E is on AC with DE ∥ BC. Prove that △ADE ~ △ABC, then that AD/AB = DE/BC.",
        "facts": ["DE ∥ BC"],
        "figure": _DE_BC,
        "steps": [
            {"id": "s1", "statement": "∠ADE = ∠ABC", "reasons": ["Corresponding angles"]},
            {"id": "s2", "statement": "∠AED = ∠ACB", "reasons": ["Corresponding angles"]},
            {"id": "s3", "statement": "△ADE ~ △ABC", "reasons": ["AA"], "after": ["s1", "s2"]},
            {
                "id": "s4",
                "statement": "AD/AB = DE/BC",
                "reasons": ["Corresponding sides of similar triangles"],
                "after": ["s3"],
            },
        ],
    },
    {
        "q": "Diagonals AC and BD of trapezium ABCD (AB ∥ DC) meet at O. Prove that △AOB ~ △COD.",
        "facts": ["AB ∥ DC"],
        "figure": {
            "points": [
                {"label": "A", "x": 0, "y": 0},
                {"label": "B", "x": 6, "y": 0},
                {"label": "C", "x": 4, "y": 3},
                {"label": "D", "x": 1, "y": 3},
                {"label": "O", "x": 2.4, "y": 1.8},
            ],
            "segments": [["A", "B"], ["B", "C"], ["C", "D"], ["D", "A"], ["A", "C"], ["B", "D"]],
        },
        "steps": [
            {"id": "s1", "statement": "∠OAB = ∠OCD", "reasons": ["Alternate angles"]},
            {"id": "s2", "statement": "∠AOB = ∠COD", "reasons": ["Vertically opposite angles"]},
            {"id": "s3", "statement": "△AOB ~ △COD", "reasons": ["AA"], "after": ["s1", "s2"]},
        ],
    },
]
_TANGENT_PROOFS: list[dict[str, Any]] = [
    {
        "q": "PA and PB are tangents from an external point P to a circle with centre O. Prove that PA = PB.",
        "facts": ["∠OAP = 90°", "∠OBP = 90°"],
        "figure": {
            "points": [
                {"label": "O", "x": 0, "y": 0},
                {"label": "A", "x": 3.6, "y": 4.8},
                {"label": "B", "x": 3.6, "y": -4.8},
                {"label": "P", "x": 10, "y": 0},
            ],
            "segments": [["P", "A"], ["P", "B"], ["O", "A"], ["O", "B"], ["O", "P"]],
            "circles": [{"center": "O", "through": "A"}],
        },
        "steps": [
            {"id": "s1", "statement": "OA = OB", "reasons": ["Radii of the same circle"]},
            {"id": "s2", "statement": "OP = OP", "reasons": ["Common side"]},
            {
                "id": "s3",
                "statement": "∠OAP = ∠OBP",
                "reasons": ["Each is 90°", "Tangent is perpendicular to the radius"],
            },
            {
                "id": "s4",
                "statement": "△OAP ≅ △OBP",
                "reasons": ["RHS"],
                "after": ["s1", "s2", "s3"],
            },
            {"id": "s5", "statement": "PA = PB", "reasons": ["CPCT"], "after": ["s4"]},
        ],
    },
]

SPEC = ClassSpec(
    ncert_class=10,
    edition_id="ncert.c10.mathematics.2023",
    book_title="Mathematics (Class 10, rationalised)",
    book_codes=("jemh1",),
    first_session="2023-24",
    citation_prefix="NCERT Mathematics Class 10",
    chapters=(
        Chapter(1, "Real Numbers", "full_step", "jemh101.pdf"),
        Chapter(2, "Polynomials", "full_step", "jemh102.pdf"),
        Chapter(3, "Pair of Linear Equations in Two Variables", "full_step", "jemh103.pdf"),
        Chapter(4, "Quadratic Equations", "full_step", "jemh104.pdf"),
        Chapter(5, "Arithmetic Progressions", "full_step", "jemh105.pdf"),
        Chapter(
            6,
            "Triangles",
            "structured_proof",
            "jemh106.pdf",
            "Similarity proofs by AA (D102) beside basic-proportionality exercises.",
        ),
        Chapter(7, "Coordinate Geometry", "full_step", "jemh107.pdf"),
        Chapter(8, "Introduction to Trigonometry", "full_step", "jemh108.pdf"),
        Chapter(9, "Some Applications of Trigonometry", "full_step", "jemh109.pdf"),
        Chapter(
            10,
            "Circles",
            "structured_proof",
            "jemh110.pdf",
            "Equal tangents by RHS (D102) beside tangent-length exercises.",
        ),
        Chapter(11, "Areas Related to Circles", "full_step", "jemh111.pdf"),
        Chapter(12, "Surface Areas and Volumes", "full_step", "jemh112.pdf"),
        Chapter(13, "Statistics", "full_step", "jemh113.pdf"),
        Chapter(14, "Probability", "full_step", "jemh114.pdf"),
    ),
    topics=(
        Topic(
            slug="real_numbers",
            title="HCF and LCM",
            chapter=1,
            step_types={
                "working": "Write the working line (e.g. the product over the HCF).",
                "answer": "Type the answer.",
            },
            templates=(
                Template("hcf_lcm_product", 5, 1201, {}, "lcm"),
                Template(
                    "prime_factorisation",
                    4,
                    1202,
                    {"primes": [2, 3, 5, 7, 11, 13], "max": 3000},
                    "factorise",
                ),
            ),
            misconceptions=(
                Misconception(
                    "hcf_lcm_swapped",
                    "answer",
                    "The HCF and LCM are mixed up — the larger one is taken as the HCF.",
                    "The HCF divides both numbers, so it can't be bigger than either; the LCM is a multiple of both.",
                    "Can the HCF of 12 and 18 be bigger than 12?",
                    "No.",
                ),
            ),
            prerequisites=("c09.algorithms",),
        ),
        Topic(
            slug="polynomials",
            title="Zeros of quadratic polynomials",
            chapter=2,
            step_types={
                "working": "Write the factorised form, e.g. (x - 2)(x - 3) = 0.",
                "answer": "Write the zeros (x = …, x = …) or the value asked for.",
            },
            templates=(
                Template("zeros_of_quadratic", 6, 1211, {}, "zeros"),
                Template("sum_product_of_zeros", 5, 1212, {}, "sum_product"),
            ),
            misconceptions=(
                Misconception(
                    "zero_sign_from_factor",
                    "answer",
                    "The zero is read off a factor with the wrong sign: (x − 3) taken to give x = −3.",
                    "A factor is 0 when x makes it 0: ask what x makes x − 3 equal 0.",
                    "What value of x makes x − 3 equal 0?",
                    "3.",
                ),
                Misconception(
                    "sum_of_zeros_sign",
                    "answer",
                    "The sum of the zeros is taken as b/a instead of −b/a.",
                    "Check on (x − 2)(x − 3) = x² − 5x + 6: the zeros add to 5, and b is −5.",
                    "For x² − 5x + 6, what do the zeros add up to?",
                    "5, which is −b.",
                ),
            ),
            malrules=(
                Malrule(
                    "sign", "answer_sign_flip", ("equation",), "zero_sign_from_factor", _SHARED
                ),
            ),
            prerequisites=("c09.algebraic_identities",),
        ),
        Topic(
            slug="linear_pairs",
            title="Pairs of linear equations",
            chapter=3,
            step_types={
                "working": "Write any line that follows from the two equations (e.g. after eliminating y).",
                "answer": "Write x = …, then the solution as (x, y).",
            },
            templates=(Template("linear_pair_system", 8, 1221, {}),),
            misconceptions=(
                Misconception(
                    "eliminate_without_matching",
                    "working",
                    "The equations are added or subtracted before the coefficients of one variable are made equal, so neither variable cancels.",
                    "Multiply one equation so a variable has the same coefficient in both, then subtract.",
                    "What can you multiply the second equation by so that y has the same coefficient?",
                    "By the number in front of y in the first one.",
                ),
                Misconception(
                    "substitute_sign_error",
                    "working",
                    "A term is moved across without changing its sign while substituting.",
                    "Do the same operation to both sides, one step at a time.",
                    "If x + y = 7, what is y on its own?",
                    "7 − x.",
                ),
            ),
            malrules=(
                Malrule(
                    "transpose",
                    "transpose_without_sign_change",
                    ("equation",),
                    "substitute_sign_error",
                    _SHARED,
                ),
            ),
            prerequisites=("c09.linear_two_variables",),
        ),
        Topic(
            slug="quadratic_equations",
            title="Solving quadratic equations; the discriminant",
            chapter=4,
            step_types={
                "working": "Write the next line, e.g. the factorised equation or the discriminant.",
                "answer": "Write the roots (x = …, x = …, or x = … ± … with the ± key) or choose the nature of the roots.",
            },
            templates=(
                Template("quadratic_by_factorisation", 8, 1231, {}, "factorise"),
                Template("quadratic_discriminant", 6, 1232, {}, "discriminant"),
                Template("quadratic_formula", 5, 1233, {}, "formula"),
            ),
            misconceptions=(
                Misconception(
                    "zero_product_misread",
                    "answer",
                    "From (x − p)(x − q) = 0 the roots are written as −p and −q.",
                    "Set each factor equal to 0 and solve it.",
                    "If x − 4 = 0, what is x?",
                    "4.",
                ),
                Misconception(
                    "discriminant_sign",
                    "working",
                    "The discriminant is computed as b² + 4ac, or the sign of c is dropped.",
                    "Write D = b² − 4ac, then substitute with brackets around each number.",
                    "For x² + 3x − 4, what is −4ac?",
                    "+16.",
                ),
                Misconception(
                    "divide_by_variable",
                    "working",
                    "Both sides are divided by x, losing the root x = 0.",
                    "Factor x out instead of dividing by it.",
                    "What happens to the root x = 0 if we divide by x?",
                    "It disappears.",
                    "Kieran (1992), The learning and teaching of school algebra.",
                ),
            ),
            malrules=(
                Malrule("sign", "answer_sign_flip", ("equation",), "zero_product_misread", _SHARED),
            ),
            prerequisites=("c10.polynomials",),
        ),
        Topic(
            slug="arithmetic_progressions",
            title="Arithmetic progressions: nth term and sum",
            chapter=5,
            step_types={
                "working": "Write the formula with the numbers put in.",
                "answer": "Type the term, the sum, or n = …",
            },
            templates=(
                Template("progression_term", 6, 1241, {"kinds": ["ap_term", "ap_sum"]}, "term_sum"),
                Template("ap_which_term", 5, 1242, {}, "which_term"),
            ),
            misconceptions=(
                Misconception(
                    "n_instead_of_n_minus_1",
                    "working",
                    "The nth term is taken as a + nd instead of a + (n − 1)d.",
                    "Check the formula on n = 1: it must give a.",
                    "What does a + nd give when n = 1?",
                    "The second term.",
                ),
            ),
            prerequisites=("c09.sequences",),
        ),
        Topic(
            slug="similar_triangles",
            title="Basic proportionality and similar triangles",
            chapter=6,
            step_types={
                "working": "Write the next line of the proportion.",
                "answer": "Write x = …",
            },
            templates=(Template("bpt_ratio", 6, 1251, {}),),
            misconceptions=(
                Misconception(
                    "ratio_parts_mismatched",
                    "working",
                    "The ratio is set up with mismatched parts (AD/AB = AE/EC), mixing a part with a whole.",
                    "Compare like with like: part to part on both sides.",
                    "If the left side is AD/DB, what must the right side be?",
                    "AE/EC.",
                ),
            ),
            prerequisites=("c08.direct_proportion", "c07.congruence"),
        ),
        Topic(
            slug="similarity_proofs",
            title="Proving triangles similar",
            chapter=6,
            step_types=_PROOF_STEP,
            templates=(
                Template(
                    "proof_bank", 3, 1252, {"items": _SIMILAR_PROOFS, "reasons": _TRIANGLE_REASONS}
                ),
            ),
            misconceptions=_proof_misconceptions(
                "Two pairs of equal angles are enough for similarity — which rule is that?"
            ),
            prerequisites=("c09.quadrilateral_proofs",),
        ),
        Topic(
            slug="coordinate_geometry",
            title="Distance, section formula and midpoint",
            chapter=7,
            step_types={
                "working": "Write the formula with the coordinates put in.",
                "answer": "Type the distance, or the point as (x, y).",
            },
            templates=(
                Template("distance_between_points", 4, 1261, {"surd": True}, "distance"),
                Template("section_point", 8, 1262, {}, "section"),
            ),
            misconceptions=(
                Misconception(
                    "section_ratio_swapped",
                    "answer",
                    "In the section formula the ratio is applied the wrong way round (m with x₁ instead of x₂).",
                    "The point is closer to the end with the larger share of the ratio's other part: check with a midpoint (1 : 1).",
                    "For the ratio m : n, which end's x is multiplied by m?",
                    "The far end, x₂.",
                ),
            ),
            prerequisites=("c09.coordinates",),
        ),
        Topic(
            slug="trigonometry",
            title="Trigonometric ratios and standard angles",
            chapter=8,
            step_types={"answer": "Type the value (you can write working lines first)."},
            templates=(
                Template("trig_ratio_from_one", 6, 1271, {}, "ratios"),
                Template("trig_standard_angles", 10, 1272, {}, "standard"),
            ),
            misconceptions=(
                Misconception(
                    "ratio_sides_swapped",
                    "answer",
                    "The opposite and adjacent sides are swapped, so sin and cos (or tan and cot) are exchanged.",
                    "Label the sides from angle A first: opposite is across from A.",
                    "Which side is opposite angle A?",
                    "The one that doesn't touch A.",
                ),
                Misconception(
                    "sin_of_sum_linear",
                    "answer",
                    "sin(A + B) is taken as sin A + sin B, or sin 2A as 2 sin A.",
                    "Test with A = B = 30°: is sin 60° equal to 2 sin 30°?",
                    "Is sin 60° equal to 1?",
                    "No, it's √3/2.",
                ),
            ),
            prerequisites=("c09.real_numbers", "c08.pythagoras"),
        ),
        Topic(
            slug="heights_distances",
            title="Heights and distances",
            chapter=9,
            step_types={
                "working": "Write h = … using the ratio.",
                "answer": "Write h = … in simplest form.",
            },
            templates=(Template("height_distance", 7, 1281, {}),),
            misconceptions=(
                Misconception(
                    "wrong_ratio_for_height",
                    "working",
                    "sin or cos is used where the height and the distance along the ground call for tan.",
                    "Name the sides you know and want: opposite and adjacent means tan.",
                    "The height is opposite the angle and the distance is adjacent. Which ratio links them?",
                    "tan.",
                ),
            ),
            prerequisites=("c10.trigonometry",),
        ),
        Topic(
            slug="tangents",
            title="Tangents to a circle",
            chapter=10,
            step_types={
                "working": "Write the next line, e.g. x^2 = …",
                "answer": "Write x = …",
            },
            templates=(Template("tangent_length", 5, 1291, {}),),
            misconceptions=(
                Misconception(
                    "tangent_not_perpendicular",
                    "working",
                    "The right angle between the tangent and the radius isn't used, so Pythagoras isn't applied.",
                    "Draw the radius to the point of contact: it meets the tangent at 90°.",
                    "What angle does the radius make with the tangent?",
                    "90°.",
                ),
            ),
            prerequisites=("c09.circles",),
        ),
        Topic(
            slug="tangent_proofs",
            title="Proving tangent theorems",
            chapter=10,
            step_types=_PROOF_STEP,
            templates=(
                Template(
                    "proof_bank", 1, 1292, {"items": _TANGENT_PROOFS, "reasons": _TANGENT_REASONS}
                ),
            ),
            misconceptions=_proof_misconceptions(
                "We have a right angle, a hypotenuse and a side — which criterion uses exactly those?"
            ),
            prerequisites=("c09.circle_proofs",),
        ),
        Topic(
            slug="circle_areas",
            title="Sectors and arcs",
            chapter=11,
            step_types={
                "working": "Write the formula with the numbers put in.",
                "answer": "Type the answer in terms of π.",
            },
            templates=(Template("sector_measure", 8, 1301, {}),),
            misconceptions=(
                Misconception(
                    "sector_without_fraction",
                    "working",
                    "The whole circle's area or circumference is used, without taking the fraction θ/360.",
                    "A sector is only part of the circle: what fraction of 360° is its angle?",
                    "What fraction of the circle is a 90° sector?",
                    "A quarter.",
                ),
            ),
            prerequisites=("c09.perimeter_area",),
        ),
        Topic(
            slug="combined_solids",
            title="Volumes of combined solids",
            chapter=12,
            step_types={
                "working": "Write the sum of the parts' volumes.",
                "answer": "Type the volume in terms of π.",
            },
            templates=(Template("combined_solid", 6, 1311, {}),),
            misconceptions=(
                Misconception(
                    "hemisphere_as_sphere",
                    "working",
                    "A hemisphere's volume is taken as the whole sphere's (4/3 πr³ instead of 2/3 πr³).",
                    "A hemisphere is half a sphere.",
                    "What is half of 4/3?",
                    "2/3.",
                ),
            ),
            prerequisites=("c09.surface_volume",),
        ),
        Topic(
            slug="statistics",
            title="Mean and mode of grouped data",
            chapter=13,
            step_types={
                "working": "Write the working line (Σfx over Σf, or the mode formula with numbers in).",
                "answer": "Type the answer.",
            },
            templates=(
                Template("grouped_mean", 5, 1321, {}, "mean"),
                Template("grouped_mode", 5, 1322, {}, "mode"),
            ),
            misconceptions=(
                Misconception(
                    "class_limit_not_mark",
                    "working",
                    "A class limit is used for x instead of the class mark (the middle of the class).",
                    "Each class is represented by its middle value.",
                    "What is the middle of the class 10–20?",
                    "15.",
                ),
                Misconception(
                    "mode_frequencies_swapped",
                    "working",
                    "f0 and f2 (the classes before and after the modal class) are swapped in the mode formula.",
                    "f0 is the class just before the modal class.",
                    "Which class's frequency is f0?",
                    "The one before the modal class.",
                ),
            ),
            prerequisites=("c09.combined_data",),
        ),
        Topic(
            slug="probability",
            title="Probability with two dice and more",
            chapter=14,
            step_types={
                "working": "Write favourable outcomes over total outcomes.",
                "answer": "Type the probability in simplest form.",
            },
            templates=(
                Template("two_dice_probability", 6, 1331, {}, "dice"),
                Template("probability_simple", 6, 1332, {}, "simple"),
            ),
            misconceptions=(
                Misconception(
                    "sums_equally_likely",
                    "working",
                    "The 11 possible sums of two dice are treated as equally likely.",
                    "List the 36 ordered outcomes and count those with the sum.",
                    "In how many ways can two dice show a sum of 7?",
                    "Six.",
                ),
            ),
            prerequisites=("c09.probability",),
        ),
    ),
)
