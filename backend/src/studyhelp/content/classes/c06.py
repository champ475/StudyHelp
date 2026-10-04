"""Class 6 — NCERT Ganita Prakash (2024), 10 chapters (ARCHITECTURE.md D99).

Treatment audit: arithmetic/algebraic chapters (patterns, angle unknowns,
prime time, perimeter & area, fractions, integers) are `full_step`;
chapters whose questions are recognition or reading tasks (number play,
data handling, constructions, symmetry) are `answer_check` — the same
split D20/D41 made for Class 5. Constructions are drawn with ruler and
compass on paper; the tutor checks the facts they rest on, not the
drawing (plan decision, 2026-10-04)."""

from studyhelp.content.spec import Chapter, ClassSpec, Malrule, Misconception, Template, Topic

_SHARED = "Shared algebra malrule library (ARCHITECTURE.md D92)."

SPEC = ClassSpec(
    ncert_class=6,
    edition_id="ncert.c06.ganita_prakash.2024",
    book_title="Ganita Prakash (Class 6)",
    book_codes=("fegp1",),
    first_session="2024-25",
    citation_prefix="NCERT Ganita Prakash Class 6",
    chapters=(
        Chapter(1, "Patterns in Mathematics", "full_step", "fegp101.pdf"),
        Chapter(2, "Lines and Angles", "full_step", "fegp102.pdf"),
        Chapter(3, "Number Play", "answer_check", "fegp103.pdf"),
        Chapter(4, "Data Handling and Presentation", "answer_check", "fegp104.pdf"),
        Chapter(5, "Prime Time", "full_step", "fegp105.pdf"),
        Chapter(6, "Perimeter and Area", "full_step", "fegp106.pdf"),
        Chapter(7, "Fractions", "full_step", "fegp107.pdf"),
        Chapter(
            8,
            "Playing with Constructions",
            "answer_check",
            "fegp108.pdf",
            "Constructions are done on paper; the tutor checks the underlying facts.",
        ),
        Chapter(9, "Symmetry", "answer_check", "fegp109.pdf"),
        Chapter(10, "The Other Side of Zero", "full_step", "fegp110.pdf"),
    ),
    topics=(
        Topic(
            slug="number_patterns",
            title="Number patterns and sequences",
            chapter=1,
            step_types={
                "difference": "How much does each number go up by? Type that number.",
                "answer": "Type the next number in the pattern.",
            },
            templates=(
                Template("sequence_next", 6, 601, {"family": "arithmetic"}, "arith"),
                Template("sequence_next", 3, 602, {"family": "squares"}, "squares"),
                Template("sequence_next", 3, 603, {"family": "triangular"}, "triangular"),
                Template("sequence_next", 4, 604, {"family": "odd_sum"}, "odd_sum"),
            ),
            misconceptions=(
                Misconception(
                    "difference_as_next_term",
                    "difference",
                    "The step between terms and the terms themselves get mixed up, so the next term is written where the difference was asked.",
                    "Point at two neighbouring terms and ask what was added to get from one to the next; then ask what to add to the last term.",
                    "What did we add to 4 to get 7?",
                    "We added 3.",
                ),
                Misconception(
                    "counts_wrong_term",
                    "answer",
                    "The pattern rule is right but it is applied to the wrong term, often the first instead of the last.",
                    "Ask the student to say the last number shown out loud, then apply the rule to that one.",
                    "Which number is the last one in the list?",
                    "It is 19.",
                ),
            ),
            prerequisites=("c05.patterns",),
        ),
        Topic(
            slug="angles",
            title="Types of angles and unknown angles",
            chapter=2,
            step_types={"answer": "Type the answer (for unknown angles, write x = ...)."},
            templates=(
                Template("angle_classify", 6, 611, {}, "classify"),
                Template("angle_unknown", 6, 612, {}, "unknown"),
            ),
            misconceptions=(
                Misconception(
                    "acute_obtuse_swap",
                    "answer",
                    "Acute and obtuse are swapped — the names are remembered but not which side of a right angle each one is.",
                    "Anchor on the right angle (a square corner): is this angle narrower or wider than a square corner?",
                    "Is this angle narrower or wider than the corner of your notebook?",
                    "It is narrower.",
                ),
                Misconception(
                    "wrong_total",
                    "answer",
                    "The angles are subtracted from the wrong total — 90° used for a straight line, or 180° for angles around a point.",
                    "Ask what all the angles together make (a square corner, a straight line, or a full turn) and how many degrees that is.",
                    "If the two angles together make a straight line, how many degrees is that?",
                    "180 degrees.",
                ),
            ),
            malrules=(
                Malrule(
                    "transpose_sign",
                    "transpose_without_sign_change",
                    ("equation",),
                    "wrong_total",
                    _SHARED,
                ),
            ),
            prerequisites=("c05.shapes_angles",),
        ),
        Topic(
            slug="number_play",
            title="Number play: digits and sums",
            chapter=3,
            step_types={"answer": "Type the number."},
            templates=(Template("digit_sum", 6, 621, {}),),
            misconceptions=(
                Misconception(
                    "skipped_digit",
                    "answer",
                    "One digit is missed or added twice while adding the digits.",
                    "Ask the student to list the digits one by one before adding.",
                    "Can you say each digit, one at a time?",
                    "5, 0, 3, 8.",
                ),
            ),
        ),
        Topic(
            slug="data_handling",
            title="Reading bar graphs",
            chapter=4,
            step_types={"answer": "Read the graph and type your answer."},
            templates=(Template("bar_chart_question", 8, 631, {}),),
            misconceptions=(
                Misconception(
                    "misread_bar",
                    "answer",
                    "A bar is read against the wrong label or the wrong gridline.",
                    "Ask the student to put a finger on the top of the bar and slide across to the scale.",
                    "Where does the top of that bar meet the scale?",
                    "At 12.",
                ),
            ),
            prerequisites=("c05.smart_charts",),
        ),
        Topic(
            slug="prime_time",
            title="Primes, composites and prime factorisation",
            chapter=5,
            step_types={
                "answer": "Type the answer (for factorisation, write it as a product of primes)."
            },
            templates=(
                Template("prime_factorisation", 6, 641, {}, "factorise"),
                Template("prime_or_composite", 6, 642, {}, "classify"),
            ),
            misconceptions=(
                Misconception(
                    "composite_factor_left",
                    "answer",
                    "Factorisation stops too early, leaving a composite factor such as 4 or 9 in the product.",
                    "Ask whether each factor can still be split; keep going until every factor is prime.",
                    "Can 4 be broken into smaller factors?",
                    "Yes, 2 times 2.",
                ),
                Misconception(
                    "odd_means_prime",
                    "answer",
                    "Every odd number is assumed to be prime.",
                    "Try dividing by small primes like 3, 5 and 7 before deciding.",
                    "Does 3 divide 51 exactly?",
                    "Yes, 51 is 3 times 17.",
                ),
            ),
            prerequisites=("c05.lcm_hcf",),
        ),
        Topic(
            slug="perimeter_area",
            title="Perimeter and area of rectangles and squares",
            chapter=6,
            step_types={
                "working": "Write the calculation with the numbers, e.g. 2(8 + 5).",
                "answer": "Type the final value.",
            },
            templates=(Template("rectangle_measure", 8, 651, {}),),
            misconceptions=(
                Misconception(
                    "area_perimeter_swap",
                    "working",
                    "Perimeter (distance around) and area (space inside) are mixed up, so length × width is used for perimeter or the sides are added for area.",
                    "Ask whether we are walking around the edge or covering the inside with squares.",
                    "Are we walking around the edge, or covering the inside?",
                    "Walking around the edge.",
                ),
                Misconception(
                    "perimeter_once",
                    "working",
                    "Length and width are added once instead of twice for the perimeter.",
                    "Trace all four sides: how many lengths and how many widths are there?",
                    "How many long sides does a rectangle have?",
                    "Two.",
                ),
            ),
            prerequisites=("c05.area_perimeter",),
        ),
        Topic(
            slug="fractions",
            title="Adding and subtracting fractions; simplest form",
            chapter=7,
            step_types={
                "working": "Rewrite both fractions with the same denominator, e.g. 3/12 + 2/12.",
                "answer": "Type the answer in its simplest form.",
            },
            templates=(
                Template("fraction_add_sub", 8, 661, {}, "add_sub"),
                Template("simplest_form", 5, 662, {}, "simplest"),
            ),
            misconceptions=(
                Misconception(
                    "add_across",
                    "working",
                    "Numerators are added and denominators are added, as if a fraction were two separate whole numbers.",
                    "Use same-sized pieces: can we add fourths and sixths before cutting them into equal pieces?",
                    "Are a fourth and a sixth the same size?",
                    "No, a fourth is bigger.",
                ),
                Misconception(
                    "not_simplified",
                    "answer",
                    "The value is right but the fraction is left with a common factor.",
                    "Ask whether the numerator and denominator share a factor, and divide both by it.",
                    "Do 6 and 8 share a factor?",
                    "Yes, 2.",
                ),
            ),
            malrules=(
                Malrule(
                    "add_across",
                    "add_fractions_across",
                    ("expression",),
                    "add_across",
                    "Payne & Squibb (1990); continues Class 5 F2 (ARCHITECTURE.md D45).",
                ),
            ),
            prerequisites=("c05.fractions_addition",),
        ),
        Topic(
            slug="constructions",
            title="Facts behind constructions",
            chapter=8,
            step_types={"answer": "Choose or type the answer."},
            templates=(
                Template(
                    "question_bank",
                    6,
                    671,
                    {
                        "items": [
                            {
                                "q": "How many right angles does a rectangle have?",
                                "a": 4,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "In a square, are the two diagonals equal in length?",
                                "a": "yes",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Which tool do we use to draw a circle?",
                                "a": "compass",
                                "choices": ["compass", "protractor", "ruler"],
                            },
                            {
                                "q": "A circle has radius 4 cm. What is its diameter in cm?",
                                "a": 8,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "How many sides of a square are equal?",
                                "a": 4,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "Do the diagonals of a rectangle bisect each other?",
                                "a": "yes",
                                "choices": ["yes", "no"],
                            },
                        ]
                    },
                ),
            ),
            misconceptions=(
                Misconception(
                    "radius_diameter",
                    "answer",
                    "Radius and diameter are confused — the diameter is taken as half the radius or equal to it.",
                    "Ask the student to draw a line from the centre to the edge, then all the way across through the centre.",
                    "How many radii fit across the circle through the centre?",
                    "Two.",
                ),
            ),
        ),
        Topic(
            slug="symmetry",
            title="Lines of symmetry and rotational symmetry",
            chapter=9,
            step_types={"answer": "Type the number."},
            templates=(Template("polygon_symmetry", 6, 681, {}),),
            misconceptions=(
                Misconception(
                    "diagonals_only",
                    "answer",
                    "Only the diagonals are counted as lines of symmetry, missing the lines through the middles of the sides.",
                    "Fold a paper square both ways: along a diagonal and through the middle of two sides.",
                    "If you fold a square in half side to side, do the halves match?",
                    "Yes, they do.",
                ),
            ),
            prerequisites=("c05.symmetry",),
        ),
        Topic(
            slug="integers",
            title="Adding and subtracting integers",
            chapter=10,
            step_types={"answer": "Type the result (you can write working lines first)."},
            templates=(Template("integer_add_sub", 10, 691, {}),),
            misconceptions=(
                Misconception(
                    "subtract_negative",
                    "answer",
                    "Subtracting a negative number is treated as subtracting the number, so 5 − (−3) becomes 5 − 3.",
                    "Use the number line or tokens: taking away a debt leaves you better off — subtracting a negative moves right.",
                    "If you take away a debt of 3, are you richer or poorer?",
                    "Richer.",
                ),
                Misconception(
                    "drop_negative",
                    "answer",
                    "The negative sign is dropped and the numbers are simply added.",
                    "Use positive and negative tokens: each pair of +1 and −1 cancels out.",
                    "What happens when a +1 token meets a −1 token?",
                    "They cancel to zero.",
                ),
            ),
            malrules=(
                Malrule(
                    "subtract_negative",
                    "subtract_negative_as_subtract",
                    ("expression",),
                    "subtract_negative",
                    "Vlassis (2004), Learning and Instruction 14(5); NCERT Class 6 Ch 10.",
                ),
                Malrule(
                    "drop_negative",
                    "add_negative_ignore_sign",
                    ("expression",),
                    "drop_negative",
                    "Vlassis (2004), Learning and Instruction 14(5).",
                ),
            ),
        ),
    ),
)
