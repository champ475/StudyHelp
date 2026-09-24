"""Structured step fields -> the free text a student would type, per topic.

The inverse of each topic's `free_text_parser.py` grammar, so evaluation
cases go through the verifier's real input path (text -> parse -> compare)
instead of a bypassed structured one. Subtraction reuses the topic's own
`render_student_text`; the light-check topics take the answer verbatim.
"""

from __future__ import annotations

from typing import Any

from studyhelp.verification.topics.subtraction_borrowing.free_text_parser import (
    render_student_text as _render_subtraction,
)

LIGHT_CHECK_TOPICS = frozenset(
    {
        "shapes_angles",
        "how_many_squares",
        "symmetry",
        "patterns",
        "smart_charts",
        "mapping",
        "boxes_sketches",
    }
)


def _hundredths(value: int) -> str:
    return f"{value // 100}.{value % 100:02d}"


def render(topic: str, step_type: str, fields: dict[str, Any]) -> str:
    if topic == "subtraction_with_borrowing":
        return _render_subtraction(step_type, fields)
    if topic in LIGHT_CHECK_TOPICS:
        return str(fields["answer"])
    if topic == "fractions_addition":
        if step_type in ("rewrite_common_denominator", "compare_fractions"):
            return (
                f"{fields['left_num']}/{fields['left_den']} {fields['op']} "
                f"{fields['right_num']}/{fields['right_den']}"
            )
        return f"{fields['num']}/{fields['den']}"
    if topic == "lcm_hcf":
        if step_type == "find_common_values":
            return ",".join(str(v) for v in fields["values"])
        return str(fields["value"])
    if topic == "decimals":
        if step_type == "align_place_value":
            return f"{_hundredths(fields['a_hundredths'])}, {_hundredths(fields['b_hundredths'])}"
        return _hundredths(fields["result_hundredths"])
    if topic == "area_perimeter":
        if step_type == "compute_area":
            return f"{fields['length']} x {fields['width']} = {fields['result']}"
        if step_type == "compute_perimeter":
            return f"2 x ({fields['length']} + {fields['width']}) = {fields['result']}"
        return str(fields["value"])
    if topic == "multiplication_division":
        if step_type == "multiply_units":
            return f"{fields['digit']} x {fields['multiplier']} = {fields['product']}"
        if step_type == "multiply_tens":
            return (
                f"{fields['digit']} x {fields['multiplier']} + {fields['carry_in']} "
                f"= {fields['product']}"
            )
        if step_type in ("divide_tens", "divide_units"):
            return (
                f"{fields['dividend_group']} / {fields['divisor']} = "
                f"{fields['quotient_digit']} remainder {fields['remainder']}"
            )
        return str(fields["value"])
    if topic == "measurement":
        if step_type == "identify_conversion_factor":
            return f"{fields['direction']}{fields['factor']}"
        return str(fields["value"])
    raise ValueError(f"no renderer for topic={topic!r} step_type={step_type!r}")
