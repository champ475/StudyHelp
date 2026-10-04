"""Class 7 — NCERT Ganita Prakash Part 1 (Ch 1–8) and Part 2 (Ch 9–15),
2025 (ARCHITECTURE.md D99/D100).

Treatment audit: procedural chapters are `full_step` (large numbers,
expressions, decimals, letter-numbers, angle pairs, triangles, fractions,
integers, HCF/LCM, data averages, equations). Recognition chapters are
`answer_check`: Number Play (parity reasoning), Geometric Twins
(congruence criteria — named, not proved, at Class 7), Constructions and
Tilings (drawing is on paper; the facts are checked)."""

from studyhelp.content.spec import Chapter, ClassSpec, Malrule, Misconception, Template, Topic

_SHARED = "Shared algebra malrule library (ARCHITECTURE.md D92)."

SPEC = ClassSpec(
    ncert_class=7,
    edition_id="ncert.c07.ganita_prakash.2025",
    book_title="Ganita Prakash (Class 7, Parts 1–2)",
    book_codes=("gegp1", "gegp2"),
    first_session="2025-26",
    citation_prefix="NCERT Ganita Prakash Class 7",
    chapters=(
        Chapter(1, "Large Numbers Around Us", "full_step", "gegp101.pdf"),
        Chapter(2, "Arithmetic Expressions", "full_step", "gegp102.pdf"),
        Chapter(3, "A Peek Beyond the Point", "full_step", "gegp103.pdf"),
        Chapter(4, "Expressions using Letter-Numbers", "full_step", "gegp104.pdf"),
        Chapter(5, "Parallel and Intersecting Lines", "full_step", "gegp105.pdf"),
        Chapter(6, "Number Play", "answer_check", "gegp106.pdf"),
        Chapter(7, "A Tale of Three Intersecting Lines", "full_step", "gegp107.pdf"),
        Chapter(8, "Working with Fractions", "full_step", "gegp108.pdf"),
        Chapter(
            9,
            "Geometric Twins",
            "answer_check",
            "gegp201.pdf",
            "Congruence criteria are named, not proved, at Class 7.",
        ),
        Chapter(10, "Operations with Integers", "full_step", "gegp202.pdf"),
        Chapter(11, "Finding Common Ground", "full_step", "gegp203.pdf"),
        Chapter(12, "Another Peek Beyond the Point", "full_step", "gegp204.pdf"),
        Chapter(13, "Connecting the Dots", "full_step", "gegp205.pdf"),
        Chapter(
            14,
            "Constructions and Tilings",
            "answer_check",
            "gegp206.pdf",
            "Constructions are done on paper; the tutor checks the underlying facts.",
        ),
        Chapter(15, "Finding the Unknown", "full_step", "gegp207.pdf"),
    ),
    topics=(
        Topic(
            slug="large_numbers",
            title="Large numbers and the Indian place-value system",
            chapter=1,
            step_types={"answer": "Type the number (you can write working lines first)."},
            templates=(
                Template("indian_place_value", 5, 701, {}, "place_value"),
                Template("large_number_add_sub", 5, 702, {}, "add_sub"),
            ),
            misconceptions=(
                Misconception(
                    "lakh_thousand_scale",
                    "answer",
                    "The size of a lakh or crore is mixed up — a lakh taken as 10,000 or a crore as 1,000,000.",
                    "Count zeros together: a thousand has 3, a lakh 5, a crore 7.",
                    "How many zeros are there in one lakh?",
                    "Five.",
                ),
                Misconception(
                    "column_misalignment",
                    "answer",
                    "Large numbers are added or subtracted with the digits lined up from the left instead of the right.",
                    "Line the numbers up by their ones digits and work right to left.",
                    "Which digits should sit in the same column?",
                    "The ones digits.",
                ),
            ),
            prerequisites=("c05.subtraction_with_borrowing",),
        ),
        Topic(
            slug="arithmetic_expressions",
            title="Evaluating arithmetic expressions (order and brackets)",
            chapter=2,
            step_types={"answer": "Type the value (you can write working lines first)."},
            templates=(Template("evaluate_arithmetic", 8, 711, {}),),
            misconceptions=(
                Misconception(
                    "left_to_right",
                    "answer",
                    "The expression is worked strictly left to right, so multiplication is done after an earlier addition.",
                    "Ask which operations are 'stronger' and should be done first, and which parts the brackets protect.",
                    "In 5 + 3 × 2, which part do we work out first?",
                    "3 × 2.",
                ),
                Misconception(
                    "minus_bracket",
                    "answer",
                    "A minus sign before a bracket is applied only to the first number inside it.",
                    "Treat the bracket as one amount being taken away; everything inside is taken away.",
                    "In 20 − (4 + 3), how much is taken away altogether?",
                    "7.",
                ),
            ),
            malrules=(
                Malrule(
                    "minus_bracket",
                    "distribute_sign_first_term_only",
                    ("expression",),
                    "minus_bracket",
                    _SHARED,
                ),
            ),
            prerequisites=("c06.integers",),
        ),
        Topic(
            slug="decimals_add_sub",
            title="Adding and subtracting decimals",
            chapter=3,
            step_types={"answer": "Type the answer as a decimal."},
            templates=(Template("decimal_arithmetic", 8, 721, {"ops": ["+", "-"]}),),
            misconceptions=(
                Misconception(
                    "align_digits_not_points",
                    "answer",
                    "Decimals are lined up by their last digits instead of by the decimal point.",
                    "Line up the decimal points first, filling empty places with zeros.",
                    "Where should the decimal points go when we write them one under the other?",
                    "In the same column.",
                ),
            ),
            prerequisites=("c05.decimals",),
        ),
        Topic(
            slug="letter_numbers",
            title="Expressions with letter-numbers: substitute and simplify",
            chapter=4,
            step_types={
                "working": "Write a working line, e.g. the expanded form.",
                "answer": "Type the value or the simplified expression.",
            },
            templates=(
                Template("substitute_value", 6, 731, {}, "substitute"),
                Template("simplify_linear_expression", 6, 732, {}, "simplify"),
            ),
            misconceptions=(
                Misconception(
                    "coefficient_concatenation",
                    "answer",
                    "When substituting, 3x with x = 4 is read as 34 instead of 3 × 4.",
                    "Remind that a number next to a letter means multiply.",
                    "What does 3x mean when x is 4?",
                    "3 times 4.",
                ),
                Misconception(
                    "distribute_first_only",
                    "working",
                    "The number outside the bracket multiplies only the first term inside.",
                    "Use an area picture: k rows of (x + m) means k x's and k m's.",
                    "If you have 3 bags each with x + 2 sweets, how many 2s are there?",
                    "Three of them.",
                ),
            ),
            malrules=(
                Malrule(
                    "distribute_first",
                    "distribute_first_term_only",
                    ("expression",),
                    "distribute_first_only",
                    _SHARED,
                ),
            ),
            prerequisites=("c07.arithmetic_expressions",),
        ),
        Topic(
            slug="angle_pairs",
            title="Angles formed by intersecting and parallel lines",
            chapter=5,
            step_types={"answer": "Write x = ... (in degrees)."},
            templates=(Template("angle_pair", 10, 741, {}),),
            misconceptions=(
                Misconception(
                    "equal_vs_supplementary",
                    "answer",
                    "Angle pairs that add up to 180° are treated as equal, or equal pairs are subtracted from 180°.",
                    "Ask the student to name the pair, then recall whether that pair is equal or adds to 180°.",
                    "Are co-interior angles equal, or do they add up to 180°?",
                    "They add up to 180°.",
                ),
            ),
            malrules=(
                Malrule(
                    "transpose_sign",
                    "transpose_without_sign_change",
                    ("equation",),
                    "equal_vs_supplementary",
                    _SHARED,
                ),
            ),
            prerequisites=("c06.angles",),
        ),
        Topic(
            slug="number_play",
            title="Parity: odd and even reasoning",
            chapter=6,
            step_types={"answer": "Choose odd or even."},
            templates=(Template("parity_rule", 6, 751, {}),),
            misconceptions=(
                Misconception(
                    "odd_plus_odd_odd",
                    "answer",
                    "Odd + odd is expected to be odd, by analogy with even + even = even.",
                    "Pair up dots: two odd groups each leave one dot over, and the two leftovers make a pair.",
                    "What happens to the two leftover dots when we join two odd groups?",
                    "They make a pair.",
                ),
            ),
            prerequisites=("c06.number_play",),
        ),
        Topic(
            slug="triangles",
            title="Triangles: angle sum and triangle inequality",
            chapter=7,
            step_types={
                "working": "Write a working line, e.g. x = 180 − (the two angles added).",
                "answer": "Write the answer.",
            },
            templates=(
                Template("triangle_third_angle", 6, 761, {}, "third_angle"),
                Template("triangle_inequality", 6, 762, {}, "inequality"),
            ),
            misconceptions=(
                Misconception(
                    "angle_sum_360",
                    "working",
                    "The angles of a triangle are taken to add up to 360°, like a quadrilateral.",
                    "Tear the three corners of a paper triangle and place them side by side: they make a straight line.",
                    "When the three corners are put together, what kind of angle do they make?",
                    "A straight angle, 180°.",
                ),
                Misconception(
                    "any_three_lengths",
                    "answer",
                    "Any three lengths are assumed to make a triangle.",
                    "Try with straws: if two short straws together are shorter than the long one, can they meet?",
                    "Can 2 cm and 3 cm sticks reach across a 10 cm stick?",
                    "No, they are too short.",
                ),
            ),
            prerequisites=("c07.angle_pairs",),
        ),
        Topic(
            slug="fraction_mul_div",
            title="Multiplying and dividing fractions",
            chapter=8,
            step_types={
                "working": "Rewrite the division as multiplication by the reciprocal.",
                "answer": "Type the answer in its simplest form.",
            },
            templates=(Template("fraction_mul_div", 10, 771, {}),),
            misconceptions=(
                Misconception(
                    "no_reciprocal",
                    "working",
                    "Dividing by a fraction is done by multiplying straight across, without flipping the divisor.",
                    "Ask how many halves fit into 3: dividing by 1/2 doubles, so we multiply by 2/1.",
                    "How many halves are there in 3 whole cakes?",
                    "Six.",
                ),
                Misconception(
                    "flip_dividend",
                    "working",
                    "The first fraction is flipped instead of the divisor.",
                    "Keep the first fraction, change ÷ to ×, flip only the second.",
                    "Which fraction tells us how big each group is?",
                    "The second one.",
                ),
            ),
            malrules=(
                Malrule(
                    "no_reciprocal",
                    "divide_fractions_without_reciprocal",
                    ("expression",),
                    "no_reciprocal",
                    "NCERT Class 7 Ch 8; Siegler et al. (2011) fraction-division misconceptions.",
                ),
                Malrule(
                    "flip_dividend",
                    "divide_fractions_flip_dividend",
                    ("expression",),
                    "flip_dividend",
                    "NCERT Class 7 Ch 8.",
                ),
            ),
            prerequisites=("c06.fractions",),
        ),
        Topic(
            slug="congruence",
            title="Congruent triangles: criteria",
            chapter=9,
            step_types={"answer": "Choose the answer."},
            templates=(
                Template(
                    "question_bank",
                    6,
                    781,
                    {
                        "items": [
                            {
                                "q": "Two triangles have all three sides equal in pairs. Which criterion shows they are congruent?",
                                "a": "SSS",
                                "choices": ["SSS", "SAS", "ASA", "RHS"],
                            },
                            {
                                "q": "Two sides and the angle between them are equal in pairs. Which criterion applies?",
                                "a": "SAS",
                                "choices": ["SSS", "SAS", "ASA", "RHS"],
                            },
                            {
                                "q": "Two angles and the side between them are equal in pairs. Which criterion applies?",
                                "a": "ASA",
                                "choices": ["SSS", "SAS", "ASA", "RHS"],
                            },
                            {
                                "q": "Two right triangles have equal hypotenuses and one equal side. Which criterion applies?",
                                "a": "RHS",
                                "choices": ["SSS", "SAS", "ASA", "RHS"],
                            },
                            {
                                "q": "Are two triangles with all three angles equal always congruent?",
                                "a": "no",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Is 'SSA' (two sides and a non-included angle) a congruence criterion?",
                                "a": "no",
                                "choices": ["yes", "no"],
                            },
                        ]
                    },
                ),
            ),
            misconceptions=(
                Misconception(
                    "aaa_congruence",
                    "answer",
                    "Equal angles are taken to guarantee congruence, ignoring size.",
                    "Draw a small and a large equilateral triangle: same angles, different sizes.",
                    "Do a small and a big equilateral triangle have the same angles?",
                    "Yes, but different sizes.",
                ),
            ),
            prerequisites=("c07.triangles",),
        ),
        Topic(
            slug="integer_mul_div",
            title="Multiplying and dividing integers",
            chapter=10,
            step_types={"answer": "Type the result."},
            templates=(Template("integer_mul_div", 10, 791, {}),),
            misconceptions=(
                Misconception(
                    "sign_rule",
                    "answer",
                    "The sign rule is misapplied — a negative times a negative is taken as negative.",
                    "Use the pattern 3 × (−2), 2 × (−2), 1 × (−2), 0 × (−2), (−1) × (−2): the product goes up by 2 each time.",
                    "What comes after 0 in −6, −4, −2, 0, ...?",
                    "2.",
                ),
            ),
            malrules=(
                Malrule(
                    "sign_flip",
                    "answer_sign_flip",
                    ("expression",),
                    "sign_rule",
                    "NCERT Class 7 Ch 10; Vlassis (2004).",
                ),
            ),
            prerequisites=("c06.integers",),
        ),
        Topic(
            slug="hcf_lcm",
            title="HCF and LCM",
            chapter=11,
            step_types={"answer": "Type the number."},
            templates=(Template("hcf_lcm", 10, 801, {}),),
            misconceptions=(
                Misconception(
                    "hcf_lcm_swap",
                    "answer",
                    "HCF and LCM are swapped — the biggest common factor is confused with the smallest common multiple.",
                    "Factors go into the numbers (so they're small); multiples come out of them (so they're big).",
                    "Is the HCF of 12 and 18 bigger or smaller than 12?",
                    "Smaller.",
                ),
            ),
            prerequisites=("c06.prime_time",),
        ),
        Topic(
            slug="decimals_mul_div",
            title="Multiplying and dividing decimals",
            chapter=12,
            step_types={"answer": "Type the answer as a decimal."},
            templates=(Template("decimal_arithmetic", 8, 811, {"ops": ["*", "/"]}),),
            misconceptions=(
                Misconception(
                    "decimal_places_product",
                    "answer",
                    "The decimal point in a product is placed by lining up the points, not by counting the decimal places in both numbers.",
                    "Estimate first: 2.5 × 3 is about 8, so 75 can't be right — it must be 7.5.",
                    "Roughly how big should 2.5 × 3 be?",
                    "About 7 or 8.",
                ),
            ),
            prerequisites=("c07.decimals_add_sub",),
        ),
        Topic(
            slug="averages",
            title="Mean and median",
            chapter=13,
            step_types={
                "working": "Write the working line (the total over the count, or the numbers in order).",
                "answer": "Type the answer.",
            },
            templates=(
                Template("mean_of_data", 6, 821, {}, "mean"),
                Template("median_of_data", 6, 822, {}, "median"),
            ),
            misconceptions=(
                Misconception(
                    "median_unsorted",
                    "working",
                    "The middle value of the list as given is taken as the median, without sorting first.",
                    "Line the values up from smallest to largest, then find the middle one.",
                    "What must we do to the numbers before picking the middle one?",
                    "Put them in order.",
                ),
                Misconception(
                    "mean_wrong_count",
                    "working",
                    "The total is divided by the wrong number of values.",
                    "Count the values out loud before dividing.",
                    "How many numbers are in the list?",
                    "Six.",
                ),
            ),
            prerequisites=("c06.data_handling",),
        ),
        Topic(
            slug="tilings",
            title="Facts behind constructions and tilings",
            chapter=14,
            step_types={"answer": "Choose or type the answer."},
            templates=(
                Template(
                    "question_bank",
                    6,
                    831,
                    {
                        "items": [
                            {
                                "q": "What is each interior angle of a regular hexagon (in degrees)?",
                                "a": 120,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "What is each interior angle of a square (in degrees)?",
                                "a": 90,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "What is each interior angle of an equilateral triangle (in degrees)?",
                                "a": 60,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "Can regular pentagons tile a floor with no gaps?",
                                "a": "no",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Can regular hexagons tile a floor with no gaps?",
                                "a": "yes",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "How many equilateral triangles meet at a point in a triangle tiling?",
                                "a": 6,
                                "kind": "numeric_value",
                            },
                        ]
                    },
                ),
            ),
            misconceptions=(
                Misconception(
                    "tiling_angle_sum",
                    "answer",
                    "It isn't connected that shapes tile only if their angles at a point add up to exactly 360°.",
                    "Ask how many copies of the angle fit around a point and whether they fill 360°.",
                    "How many 108° angles fit around a point?",
                    "Three, with a gap.",
                ),
            ),
            prerequisites=("c06.constructions",),
        ),
        Topic(
            slug="linear_equations",
            title="Finding the unknown: linear equations",
            chapter=15,
            step_types={
                "working": "Write the next line of your working.",
                "answer": "Write x = ...",
            },
            templates=(
                Template("linear_equation_one_step", 6, 841, {}, "one_step"),
                Template("linear_equation_two_step", 8, 842, {}, "two_step"),
            ),
            misconceptions=(
                Misconception(
                    "transpose_no_sign_change",
                    "working",
                    "A term is moved to the other side without changing its sign.",
                    "Use a balance: to remove 3 from the left pan, take 3 from the right pan too.",
                    "If you take 3 away from one side of a balance, what must you do to the other side?",
                    "Take 3 away too.",
                ),
                Misconception(
                    "divide_wrong_way",
                    "answer",
                    "To undo multiplication the coefficient is put on top: 2x = 7 becomes x = 2/7.",
                    "Ask what single x is when two of them make 7.",
                    "If two x's make 7, how much is one x?",
                    "Half of 7.",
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
                Malrule(
                    "reciprocal", "answer_reciprocal", ("equation",), "divide_wrong_way", _SHARED
                ),
            ),
            prerequisites=("c07.letter_numbers",),
        ),
    ),
)
