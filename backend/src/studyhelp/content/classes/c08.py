"""Class 8 — NCERT Ganita Prakash Part 1 (Ch 1–7) and Part 2 (Ch 8–14),
2025 (ARCHITECTURE.md D99/D101). Part 2's chapters are numbered 1–7 in
the book; here they follow on from Part 1, as for Class 7.

Treatment audit: procedural chapters are `full_step` (squares and roots,
exponent laws, quadrilateral angles, algebraic products, proportion,
percentages, Pythagoras, data, equations, area). Recognition chapters are
`answer_check`: A Story of Numbers (number systems — reading and writing,
not procedure), Number Play (divisibility reasoning), Exploring Some
Geometric Themes (fractals are drawn; the polyhedra half is checked via
Euler's formula)."""

from studyhelp.content.spec import Chapter, ClassSpec, Malrule, Misconception, Template, Topic

_SHARED = "Shared algebra malrule library (ARCHITECTURE.md D92)."

SPEC = ClassSpec(
    ncert_class=8,
    edition_id="ncert.c08.ganita_prakash.2025",
    book_title="Ganita Prakash (Class 8, Parts 1–2)",
    book_codes=("hegp1", "hegp2"),
    first_session="2025-26",
    citation_prefix="NCERT Ganita Prakash Class 8",
    chapters=(
        Chapter(1, "A Square and A Cube", "full_step", "hegp101.pdf"),
        Chapter(2, "Power Play", "full_step", "hegp102.pdf"),
        Chapter(
            3,
            "A Story of Numbers",
            "answer_check",
            "hegp103.pdf",
            "Number systems (Roman, Egyptian, place value) are read and written, not worked step by step.",
        ),
        Chapter(4, "Quadrilaterals", "full_step", "hegp104.pdf"),
        Chapter(5, "Number Play", "answer_check", "hegp105.pdf"),
        Chapter(6, "We Distribute, Yet Things Multiply", "full_step", "hegp106.pdf"),
        Chapter(7, "Proportional Reasoning-1", "full_step", "hegp107.pdf"),
        Chapter(8, "Fractions in Disguise", "full_step", "hegp201.pdf"),
        Chapter(9, "The Baudhayana-Pythagoras Theorem", "full_step", "hegp202.pdf"),
        Chapter(10, "Proportional Reasoning-2", "full_step", "hegp203.pdf"),
        Chapter(
            11,
            "Exploring Some Geometric Themes",
            "answer_check",
            "hegp204.pdf",
            "Fractals are drawn on paper; the polyhedra facts (Euler's formula) are checked.",
        ),
        Chapter(12, "Tales by Dots and Lines", "full_step", "hegp205.pdf"),
        Chapter(13, "Algebra Play", "full_step", "hegp206.pdf"),
        Chapter(14, "Area", "full_step", "hegp207.pdf"),
    ),
    topics=(
        Topic(
            slug="squares_cubes",
            title="Squares, cubes and their roots",
            chapter=1,
            step_types={"answer": "Type the number (or choose)."},
            templates=(
                Template("square_root", 6, 801, {}, "square_root"),
                Template("square_root", 4, 802, {"cube": True}, "cube_root"),
                Template("perfect_square_check", 4, 803, {}, "perfect_square"),
            ),
            misconceptions=(
                Misconception(
                    "root_as_half",
                    "answer",
                    "The square root is taken to be half the number (√64 = 32), or the cube root a third of it.",
                    "Check the answer by multiplying it by itself: does 32 × 32 give 64?",
                    "What number times itself makes 64?",
                    "8.",
                ),
                Misconception(
                    "square_ends_in_digit",
                    "answer",
                    "Any number ending in 1, 4, 5, 6 or 9 is taken to be a perfect square.",
                    "The last digit can rule a square out, but never prove it is one; find the root or the prime factors.",
                    "Does 26 end in 6? Is it a perfect square?",
                    "Yes it ends in 6, but no, it isn't a square.",
                ),
            ),
            prerequisites=("c06.prime_time",),
        ),
        Topic(
            slug="exponents",
            title="Exponent laws and standard form",
            chapter=2,
            step_types={"answer": "Write a single power, like 2^7 (or type the number asked for)."},
            templates=(
                Template("exponent_law", 10, 811, {}, "laws"),
                Template("standard_form_exponent", 4, 812, {}, "standard_form"),
            ),
            misconceptions=(
                Misconception(
                    "exponents_multiplied",
                    "answer",
                    "When multiplying powers of the same base, the exponents are multiplied instead of added.",
                    "Write the powers out as repeated multiplication and count the factors.",
                    "How many 2s are there in 2 × 2 × 2 multiplied by 2 × 2?",
                    "Five.",
                ),
                Misconception(
                    "power_of_power_added",
                    "answer",
                    "For a power of a power, the exponents are added instead of multiplied.",
                    "Write (a³)² as a³ × a³ and count the a's.",
                    "How many a's are in a³ × a³?",
                    "Six.",
                ),
                Misconception(
                    "power_as_product",
                    "answer",
                    "A power is read as base times exponent (2⁵ = 10).",
                    "An exponent counts how many times the base is multiplied by itself.",
                    "What is 2 × 2 × 2 × 2 × 2?",
                    "32.",
                ),
            ),
            malrules=(
                Malrule(
                    "exponents_multiplied",
                    "exponents_multiplied_not_added",
                    ("expression",),
                    "exponents_multiplied",
                    "Matz (1982), Towards a process model for high school algebra errors.",
                ),
                Malrule(
                    "power_of_power_added",
                    "power_of_power_added",
                    ("expression",),
                    "power_of_power_added",
                    "Matz (1982), Towards a process model for high school algebra errors.",
                ),
            ),
            prerequisites=("c08.squares_cubes",),
        ),
        Topic(
            slug="number_systems",
            title="Number systems through history",
            chapter=3,
            step_types={"answer": "Choose or type the answer."},
            templates=(
                Template(
                    "question_bank",
                    6,
                    821,
                    {
                        "items": [
                            {
                                "q": "What number does the Roman numeral XIV stand for?",
                                "a": 14,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "What number does the Roman numeral XLII stand for?",
                                "a": 42,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "What number does the Roman numeral MCM stand for?",
                                "a": 1900,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "Does the Roman number system have a symbol for zero?",
                                "a": "no",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "In our place-value system, what is the value of the 7 in 4,72,315?",
                                "a": 70000,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "In base 2 (binary), what number does 1011 stand for?",
                                "a": 11,
                                "kind": "numeric_value",
                            },
                        ]
                    },
                ),
            ),
            misconceptions=(
                Misconception(
                    "roman_subtractive",
                    "answer",
                    "Roman numerals are always added symbol by symbol, missing that a smaller symbol before a larger one is subtracted (IV = 4).",
                    "Read the numeral in pairs: if a smaller symbol comes first, take it away from the next one.",
                    "In IX, which symbol is smaller, and where is it?",
                    "I, and it comes before X, so it's 9.",
                ),
            ),
            prerequisites=("c07.large_numbers",),
        ),
        Topic(
            slug="quadrilaterals",
            title="Angles and properties of quadrilaterals",
            chapter=4,
            step_types={
                "answer": "Write x = ... (or choose the answer).",
            },
            templates=(
                Template("quadrilateral_angle", 6, 831, {}, "angle_sum"),
                Template(
                    "question_bank",
                    5,
                    832,
                    {
                        "items": [
                            {
                                "q": "Is every square a rectangle?",
                                "a": "yes",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Is every rectangle a square?",
                                "a": "no",
                                "choices": ["yes", "no"],
                            },
                            {
                                "q": "Which quadrilateral has all sides equal but its angles need not be right angles?",
                                "a": "rhombus",
                                "choices": ["rectangle", "rhombus", "trapezium", "kite"],
                            },
                            {
                                "q": "In a parallelogram, one angle is 70°. What is the angle next to it (in degrees)?",
                                "a": 110,
                                "kind": "numeric_value",
                            },
                            {
                                "q": "Do the diagonals of a rectangle have equal lengths?",
                                "a": "yes",
                                "choices": ["yes", "no"],
                            },
                        ]
                    },
                    "properties",
                ),
            ),
            misconceptions=(
                Misconception(
                    "angle_sum_180",
                    "answer",
                    "The angles of a quadrilateral are taken to add up to 180°, as in a triangle.",
                    "Cut the quadrilateral along a diagonal into two triangles and add their angles.",
                    "Into how many triangles does one diagonal split a quadrilateral?",
                    "Two, so 2 × 180 = 360.",
                ),
                Misconception(
                    "class_inclusion",
                    "answer",
                    "Shape families are seen as separate: a square is not counted as a rectangle or a rhombus.",
                    "List the rectangle's rules (four right angles) and test the square against each one.",
                    "Does a square have four right angles?",
                    "Yes, so it is a rectangle too.",
                ),
            ),
            prerequisites=("c07.triangles",),
        ),
        Topic(
            slug="divisibility",
            title="Divisibility reasoning",
            chapter=5,
            step_types={"answer": "Choose the answer."},
            templates=(Template("divisibility", 8, 841, {}),),
            misconceptions=(
                Misconception(
                    "last_digit_rule_for_all",
                    "answer",
                    "The last-digit test (used for 2, 5 and 10) is applied to 3 or 9, whose test uses the digit sum.",
                    "Ask which divisors look at the last digits and which look at the sum of all the digits.",
                    "Which test do we use for 9 — the last digit or the digit sum?",
                    "The digit sum.",
                ),
            ),
            prerequisites=("c06.prime_time",),
        ),
        Topic(
            slug="algebraic_products",
            title="Multiplying expressions and the identities",
            chapter=6,
            step_types={
                "working": "Write a working line.",
                "answer": "Write the expanded, collected expression.",
            },
            templates=(Template("expand_product", 10, 851, {}),),
            misconceptions=(
                Misconception(
                    "square_of_sum",
                    "answer",
                    "(a + b)² is written as a² + b², leaving out the middle term 2ab.",
                    "Draw a square of side a + b and split it into four pieces; count every piece.",
                    "If a square has side 3 + 2, is its area 3² + 2²?",
                    "No, it's 25, not 13.",
                ),
                Misconception(
                    "partial_distribution",
                    "answer",
                    "Only some of the products are formed when multiplying two brackets (first × first and last × last).",
                    "Every term in the first bracket must multiply every term in the second.",
                    "How many products do we get from (x + 2)(x + 3)?",
                    "Four.",
                ),
            ),
            malrules=(
                Malrule(
                    "square_of_sum",
                    "square_of_sum_as_sum_of_squares",
                    ("expression",),
                    "square_of_sum",
                    "Matz (1982), Towards a process model for high school algebra errors.",
                ),
            ),
            prerequisites=("c07.letter_numbers",),
        ),
        Topic(
            slug="direct_proportion",
            title="Ratios, unitary method and direct proportion",
            chapter=7,
            step_types={
                "working": "Write a working line (e.g. the cost of one).",
                "answer": "Type the answer.",
            },
            templates=(
                Template("unitary_method", 6, 861, {}, "unitary"),
                Template("ratio_simplest", 5, 862, {}, "ratio"),
            ),
            misconceptions=(
                Misconception(
                    "additive_reasoning",
                    "answer",
                    "A proportion is handled by adding the same amount instead of multiplying by the same factor.",
                    "Find the cost of one first, then scale up.",
                    "If 3 pens cost ₹30, how much does 1 pen cost?",
                    "₹10.",
                ),
            ),
            prerequisites=("c07.fraction_mul_div",),
        ),
        Topic(
            slug="percentages",
            title="Percentages as fractions",
            chapter=8,
            step_types={"answer": "Type the answer (use the % sign for a percentage)."},
            templates=(
                Template("percentage", 6, 871, {"kinds": ["of"]}, "of"),
                Template("percentage", 5, 872, {"kinds": ["as_percent"]}, "as_percent"),
                Template("percentage", 5, 873, {"kinds": ["change"]}, "change"),
            ),
            misconceptions=(
                Misconception(
                    "percent_of_new",
                    "answer",
                    "The percentage change is worked out on the new amount instead of the original.",
                    "Ask what the change is being compared with — where did we start?",
                    "A price goes from ₹200 to ₹250. Is the ₹50 rise compared with 200 or 250?",
                    "With 200.",
                ),
                Misconception(
                    "percent_as_number",
                    "answer",
                    "A percentage is treated as a plain number (25% as 25) instead of a fraction of 100.",
                    "Read 'per cent' as 'out of a hundred'.",
                    "What fraction is 25 out of 100?",
                    "A quarter.",
                ),
            ),
            prerequisites=("c07.fraction_mul_div",),
        ),
        Topic(
            slug="pythagoras",
            title="The Baudhayana-Pythagoras theorem",
            chapter=9,
            step_types={
                "working": "Write the next line, e.g. c^2 = ...",
                "answer": "Write c = ... (or choose the answer).",
            },
            templates=(
                Template("pythagoras", 8, 881, {}, "side"),
                Template("pythagorean_triple_check", 4, 882, {}, "triple"),
            ),
            misconceptions=(
                Misconception(
                    "add_sides_not_squares",
                    "working",
                    "The sides are added (a + b = c) instead of their squares.",
                    "Draw squares on each side and compare their areas.",
                    "For legs 3 and 4, is the hypotenuse 7?",
                    "No — 3² + 4² = 25, so it's 5.",
                ),
                Misconception(
                    "forgot_square_root",
                    "answer",
                    "c² is found but taken as the length itself, forgetting the square root.",
                    "c² is the area of the square on the side; the side is its square root.",
                    "If c² = 25, what is c?",
                    "5.",
                ),
            ),
            malrules=(
                Malrule(
                    "sqrt_of_sum",
                    "sqrt_of_sum_as_sum_of_sqrts",
                    ("equation",),
                    "add_sides_not_squares",
                    "Matz (1982), Towards a process model for high school algebra errors.",
                ),
            ),
            prerequisites=("c08.squares_cubes",),
        ),
        Topic(
            slug="inverse_proportion",
            title="Inverse proportion",
            chapter=10,
            step_types={
                "working": "Write a working line (e.g. the total work).",
                "answer": "Type the answer.",
            },
            templates=(Template("inverse_proportion", 6, 891, {}),),
            misconceptions=(
                Misconception(
                    "treat_as_direct",
                    "answer",
                    "An inverse proportion is treated as direct: more workers is taken to mean more days.",
                    "Ask whether adding workers should make the job take longer or shorter.",
                    "If more people help build the wall, does it take more days or fewer?",
                    "Fewer.",
                ),
            ),
            prerequisites=("c08.direct_proportion",),
        ),
        Topic(
            slug="polyhedra",
            title="Faces, vertices and edges (Euler's formula)",
            chapter=11,
            step_types={"answer": "Write x = ..."},
            templates=(Template("euler_formula", 6, 901, {}),),
            misconceptions=(
                Misconception(
                    "euler_sign",
                    "answer",
                    "Euler's formula is remembered with the wrong signs (F + V + E = 2 or F − V + E = 2).",
                    "Check the formula on a cube you know: 6 faces, 8 vertices, 12 edges.",
                    "What is 6 + 8 − 12?",
                    "2.",
                ),
            ),
            prerequisites=("c07.tilings",),
        ),
        Topic(
            slug="data_spread",
            title="Mean, median and range",
            chapter=12,
            step_types={
                "working": "Write the working line (e.g. largest − smallest, or total over count).",
                "answer": "Type the answer.",
            },
            templates=(
                Template("range_of_data", 5, 911, {}, "range"),
                Template("mean_of_data", 5, 912, {}, "mean"),
            ),
            misconceptions=(
                Misconception(
                    "range_first_last",
                    "answer",
                    "The range is found from the first and last values as listed, not the largest and smallest.",
                    "Find the biggest and the smallest values first.",
                    "Which is the largest value in the list?",
                    "The biggest one, wherever it is.",
                ),
            ),
            prerequisites=("c07.averages",),
        ),
        Topic(
            slug="linear_equations",
            title="Equations with the unknown on both sides",
            chapter=13,
            step_types={
                "working": "Write the next line of your working.",
                "answer": "Write x = ...",
            },
            templates=(Template("linear_equation_both_sides", 8, 921, {}),),
            misconceptions=(
                Misconception(
                    "transpose_no_sign_change",
                    "working",
                    "A term is moved to the other side without changing its sign.",
                    "Use a balance: whatever is removed from one pan is removed from the other.",
                    "If we take 3x away from the left side, what must happen on the right?",
                    "Take 3x away there too.",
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
            prerequisites=("c07.linear_equations",),
        ),
        Topic(
            slug="area",
            title="Area of parallelograms, triangles and trapeziums",
            chapter=14,
            step_types={
                "working": "Write the area formula with the numbers put in.",
                "answer": "Type the area.",
            },
            templates=(Template("quadrilateral_area", 8, 931, {}),),
            misconceptions=(
                Misconception(
                    "slant_side_as_height",
                    "working",
                    "The slanted side is used as the height instead of the perpendicular height.",
                    "The height must meet the base at a right angle — imagine the parallelogram cut and rearranged into a rectangle.",
                    "After cutting and moving the triangle, what is the rectangle's height?",
                    "The perpendicular height.",
                ),
                Misconception(
                    "triangle_forgot_half",
                    "working",
                    "The triangle's area is taken as base × height, forgetting the half.",
                    "Two copies of the triangle make a parallelogram.",
                    "What fraction of the parallelogram is one triangle?",
                    "Half.",
                ),
            ),
            prerequisites=("c06.perimeter_area",),
        ),
    ),
)
