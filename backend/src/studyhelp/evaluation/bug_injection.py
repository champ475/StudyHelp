"""Bug-injection generators: correct step -> the wrong step a student holding
a given misconception would produce (ARCHITECTURE.md D86).

Each generator models the *process* described in the buggy-rule library
entry and its cited literature (e.g. B1: "subtract the smaller digit from
the larger, never borrow"), written independently of the matcher's
predicate in `classification/rule_matcher.py`. That independence is the
point: the evaluation then measures whether a signature fires on the bug it
names, whether it also fires on *other* bugs' output (collisions, which
first-match-wins ordering otherwise hides), and whether it fires on random
single-field slips no rule generated.

`slips()` produces those non-systematic, careless-error controls: every
single-field off-by-one (and, for multi-digit values, off-by-ten)
perturbation of the correct step. Their ground truth is "no known
misconception" (`None`).

Limitation, stated once here and in docs/confidence_methodology.md: this
measures signature *specificity* on a constructed mixture of bugs and slips.
It cannot measure the real-world base rate of each bug among children's
errors; per-rule precision should be re-estimated from reviewed pilot data.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from math import gcd
from typing import Any

from studyhelp.schemas.step_schema import Problem, StepNode

_Fields = dict[str, Any]
_Generator = Callable[[Problem, StepNode], list[_Fields]]


@dataclass(frozen=True)
class InjectedCase:
    problem_id: str
    topic: str
    step_id: str
    step_type: str
    correct: _Fields
    student: _Fields
    true_misconception_id: str | None
    """The misconception that generated `student`; `None` for a random slip."""
    true_bug_code: str | None
    origin: str
    """`"bug:<bug_code>"` or `"slip:<field><delta>"`."""


def _predecessor(problem: Problem, node: StepNode) -> StepNode | None:
    return next((n for n in problem.step_graph if node.step_id in n.next), None)


def _lent_before(problem: Problem, column: str) -> bool:
    return any(
        n.type == "borrow" and n.expected_state.get("from_column") == column
        for n in problem.step_graph
    )


# --- subtraction with borrowing (Brown & Burton 1978; VanLehn 1990) --------


def _b1(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    original = c["minuend_digit"] - 10
    if c["minuend_digit"] < 10 or original >= c["subtrahend_digit"]:
        return []
    return [{**c, "minuend_digit": original, "result_digit": c["subtrahend_digit"] - original}]


def _b4(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    if not _lent_before(problem, c["column"]):
        return []
    return [{**c, "minuend_digit": c["minuend_digit"] + 1, "result_digit": c["result_digit"] + 1}]


def _b2(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    # A borrow into a zero column is B3's territory by the library's own
    # definition (B3 covers "doesn't decrement the ultimate lender" there).
    if c["to_digit_before"] == 0:
        return []
    return [{**c, "from_digit_after": c["from_digit_before"]}]


def _b3(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    if c["to_digit_before"] != 0:
        return []
    return [{**c, "to_digit_after": 9}]


def _b5(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    if c["minuend_digit"] == c["subtrahend_digit"]:
        return []
    return [{**c, "borrow_needed": not c["borrow_needed"]}]


def _b6(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    digits = str(c["value"])
    if "digits" not in c or len(digits) < 2 or len(set(digits)) != len(digits):
        return []
    return [{**c, "value": int(digits[::-1])}]


# --- fractions (Ni & Zhou 2005) --------------------------------------------


def _f1(problem: Problem, node: StepNode) -> list[_Fields]:
    g = problem.given
    c = node.expected_state
    if g.get("a_den") == g.get("b_den"):
        return []
    return [
        {
            **c,
            "left_num": g["a_num"],
            "left_den": g["a_den"],
            "right_num": g["b_num"],
            "right_den": g["b_den"],
        }
    ]


def _double_den(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    return [{**c, "den": c["den"] * 2}]


def _f3(problem: Problem, node: StepNode) -> list[_Fields]:
    prev = _predecessor(problem, node)
    if prev is None or "num" not in prev.expected_state:
        return []
    num, den = prev.expected_state["num"], prev.expected_state["den"]
    if gcd(num, den) == 1:
        return []
    return [{"num": num, "den": den}]


def _f5(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    left, right = c["left_num"], c["right_num"]
    naive = "<" if left < right else ">" if left > right else "="
    if naive == c["op"]:
        return []
    return [{**c, "op": naive}]


# --- LCM / HCF (Sutarto et al. 2021) ----------------------------------------


def _lh1(problem: Problem, node: StepNode) -> list[_Fields]:
    values = node.expected_state["values"]
    if len(values) < 2:
        return []
    step = values[1] - values[0]
    return [{"values": values[1:] + [values[-1] + step]}]


def _lh2(problem: Problem, node: StepNode) -> list[_Fields]:
    a, b, op = problem.given["a"], problem.given["b"], problem.given["op"]
    values = node.expected_state["values"]
    if op == "hcf":
        # A factor of only one of the two numbers, mistaken for a common one.
        extras = [d for d in range(2, max(a, b) + 1) if (a % d == 0) != (b % d == 0)]
    else:
        limit = max(values) if values else a * b
        extras = [m for m in range(min(a, b), limit + 1) if (m % a == 0) != (m % b == 0)]
    extras = [e for e in extras if e not in values]
    if not extras:
        return []
    return [{"values": sorted([*values, extras[0]])}]


# --- decimals (Moloney & Stacey 1996; Steinle & Stacey 2004) ---------------


def _dec1(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    out = []
    for key in ("a_hundredths", "b_hundredths"):
        value = c[key]
        if value % 10 == 0 and value % 100 != 0:
            whole, rest = divmod(value, 100)
            out.append({**c, key: whole * 100 + rest // 10})
    return out


def _times_ten(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    if not c.get("result_hundredths"):
        return []
    return [{**c, "result_hundredths": c["result_hundredths"] * 10}]


# --- area / perimeter --------------------------------------------------------


def _area_result(fn: Callable[[int, int], int]) -> _Generator:
    def gen(problem: Problem, node: StepNode) -> list[_Fields]:
        c = node.expected_state
        wrong = fn(c["length"], c["width"])
        return [] if wrong == c["result"] else [{**c, "result": wrong}]

    return gen


# --- multiplication / division ----------------------------------------------


def _md1(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    if not c["carry_in"]:
        return []
    return [{**c, "carry_in": 0, "product": c["digit"] * c["multiplier"]}]


def _md2(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    if c["dividend_group"] < 10:
        return []
    group = c["dividend_group"] % 10
    return [
        {
            **c,
            "dividend_group": group,
            "quotient_digit": group // c["divisor"],
            "remainder": group % c["divisor"],
        }
    ]


def _md4(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    if not c["remainder"]:
        return []
    return [{**c, "remainder": 0}]


# --- measurement --------------------------------------------------------------


def _me1(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    return [{**c, "direction": "/" if c["direction"] == "x" else "x"}]


def _me2(problem: Problem, node: StepNode) -> list[_Fields]:
    c = node.expected_state
    return [{**c, "factor": f} for f in (10, 100, 1000) if f != c["factor"]]


# --- light-check topics -------------------------------------------------------


def _answer_swap(pairs: dict[str, str]) -> _Generator:
    def gen(problem: Problem, node: StepNode) -> list[_Fields]:
        answer = str(node.expected_state["answer"]).strip().lower()
        return [{"answer": pairs[answer]}] if answer in pairs else []

    return gen


def _sym1(problem: Problem, node: StepNode) -> list[_Fields]:
    return [{"answer": "1"}] if str(node.expected_state["answer"]).strip() == "0" else []


@dataclass(frozen=True)
class BugSpec:
    misconception_id: str
    bug_code: str
    topic: str
    step_type: str
    generate: _Generator


BUG_SPECS: list[BugSpec] = [
    BugSpec("subtraction_borrowing.smaller_from_larger", "B1-smaller-from-larger", "subtraction_with_borrowing", "subtract_column", _b1),
    BugSpec("subtraction_borrowing.no_decrement_after_borrow", "B2-no-decrement-after-borrow", "subtraction_with_borrowing", "borrow", _b2),
    BugSpec("subtraction_borrowing.borrow_across_zero", "B3-borrow-across-zero", "subtraction_with_borrowing", "borrow", _b3),
    BugSpec("subtraction_borrowing.stale_borrow_digit", "B4-stale-borrow-digit", "subtraction_with_borrowing", "subtract_column", _b4),
    BugSpec("subtraction_borrowing.reversed_borrow_judgment", "B5-reversed-borrow-judgment", "subtraction_with_borrowing", "compare_column", _b5),
    BugSpec("subtraction_borrowing.digit_order_reversed", "B6-digit-order-reversed", "subtraction_with_borrowing", "write_final_answer", _b6),
    BugSpec("fractions_addition.no_common_denominator", "F1-no-common-denominator", "fractions_addition", "rewrite_common_denominator", _f1),
    BugSpec("fractions_addition.add_across", "F2-add-across", "fractions_addition", "add_numerators", _double_den),
    BugSpec("fractions_addition.forgot_to_simplify", "F3-forgot-to-simplify", "fractions_addition", "simplify_fraction", _f3),
    BugSpec("fractions_addition.subtract_across", "F4-subtract-across", "fractions_addition", "subtract_numerators", _double_den),
    BugSpec("fractions_addition.compares_numerators_only", "F5-compares-numerators-only", "fractions_addition", "compare_fractions", _f5),
    BugSpec("lcm_hcf.list_shifted_by_one", "LH1-list-shifted-by-one", "lcm_hcf", "find_common_values", _lh1),
    BugSpec("lcm_hcf.extra_non_common_value", "LH2-extra-non-common-value", "lcm_hcf", "find_common_values", _lh2),
    BugSpec("decimals.tenths_written_as_hundredths", "DEC1-tenths-written-as-hundredths", "decimals", "align_place_value", _dec1),
    BugSpec("decimals.decimal_point_shifted", "DEC2-decimal-point-shifted", "decimals", "compute_result", _times_ten),
    BugSpec("decimals.decimal_point_shifted_final", "DEC4-decimal-point-shifted-final", "decimals", "write_final_answer", _times_ten),
    BugSpec("area_perimeter.formula_confusion", "AP1-formula-confusion", "area_perimeter", "compute_area", _area_result(lambda length, width: 2 * (length + width))),
    BugSpec("area_perimeter.area_as_sum", "AP3-area-as-sum", "area_perimeter", "compute_area", _area_result(lambda length, width: length + width)),
    BugSpec("area_perimeter.forgot_times_two", "AP2-forgot-times-two", "area_perimeter", "compute_perimeter", _area_result(lambda length, width: length + width)),
    BugSpec("area_perimeter.perimeter_uses_area_formula", "AP5-perimeter-uses-area-formula", "area_perimeter", "compute_perimeter", _area_result(lambda length, width: length * width)),
    BugSpec("multiplication_division.forgot_carry", "MD1-forgot-carry", "multiplication_division", "multiply_tens", _md1),
    BugSpec("multiplication_division.misplaced_remainder", "MD2-misplaced-remainder", "multiplication_division", "divide_units", _md2),
    BugSpec("multiplication_division.divide_tens_drops_remainder", "MD4-divide-tens-drops-remainder", "multiplication_division", "divide_tens", _md4),
    BugSpec("measurement.wrong_direction", "ME1-wrong-direction", "measurement", "identify_conversion_factor", _me1),
    BugSpec("measurement.wrong_factor", "ME2-wrong-factor", "measurement", "identify_conversion_factor", _me2),
    BugSpec("shapes_angles.acute_obtuse_swap", "SA1-acute-obtuse-swap", "shapes_angles", "shapes_angles_answer", _answer_swap({"acute": "obtuse", "obtuse": "acute"})),
    BugSpec("shapes_angles.right_straight_swap", "SA2-right-straight-swap", "shapes_angles", "shapes_angles_answer", _answer_swap({"right": "straight", "straight": "right"})),
    BugSpec("symmetry.assumes_nonzero_symmetry", "SYM1-assumes-nonzero-symmetry", "symmetry", "symmetry_answer", _sym1),
]  # fmt: skip


def _slip_values(value: int) -> list[tuple[str, int]]:
    deltas = [1, -1] + ([10, -10] if abs(value) >= 10 else [])
    return [(f"{d:+d}", value + d) for d in deltas if value + d >= 0]


def slips(problem: Problem, node: StepNode) -> list[tuple[str, _Fields]]:
    """Every single-field careless slip of the correct step: integer fields
    off by one (and by ten for multi-digit values). Column names, booleans,
    operators and answer strings are left alone — changing those is a
    different *kind* of error, not a slip."""
    c = node.expected_state
    out: list[tuple[str, _Fields]] = []
    for key, value in c.items():
        if isinstance(value, bool) or not isinstance(value, int):
            continue
        for label, new in _slip_values(value):
            out.append((f"{key}{label}", {**c, key: new}))
    return out


def inject_all(problems: list[Problem]) -> list[InjectedCase]:
    """Every applicable bug injection and every slip, across every seeded
    problem node. Deterministic: same fixtures -> same cases, same order."""
    cases: list[InjectedCase] = []
    for problem in problems:
        topic = problem.ncert_ref.topic
        for node in problem.step_graph:
            bug_outputs: list[_Fields] = []
            for spec in BUG_SPECS:
                if spec.topic != topic or spec.step_type != node.type:
                    continue
                for student in spec.generate(problem, node):
                    if student == node.expected_state:
                        continue
                    bug_outputs.append(student)
                    cases.append(
                        InjectedCase(
                            problem_id=problem.problem_id,
                            topic=topic,
                            step_id=node.step_id,
                            step_type=node.type,
                            correct=dict(node.expected_state),
                            student=student,
                            true_misconception_id=spec.misconception_id,
                            true_bug_code=spec.bug_code,
                            origin=f"bug:{spec.bug_code}",
                        )
                    )
            for label, student in slips(problem, node):
                # A slip identical to some bug's output (e.g. a +1 on a
                # borrow's lender digit reproduces B2 exactly) has no
                # defensible single ground truth — dropped, not labelled
                # arbitrarily either way.
                if student in bug_outputs:
                    continue
                cases.append(
                    InjectedCase(
                        problem_id=problem.problem_id,
                        topic=topic,
                        step_id=node.step_id,
                        step_type=node.type,
                        correct=dict(node.expected_state),
                        student=student,
                        true_misconception_id=None,
                        true_bug_code=None,
                        origin=f"slip:{label}",
                    )
                )
    return cases
