"""Geometry statements for structured two-column proofs (ARCHITECTURE.md
D102): segments, triangles and the facts between them, and *statement*
equivalence — "is this the same claim?" — which is different from the
solution-set equivalence algebra steps use.

Representation (shared by the text grammar, the MathJSON converter, the
renderers and the leakage filter):

- a **point** is a one-letter capital symbol (`A`);
- a **segment** `AB` is the product of its two points — exactly what the
  editor sends for `AB` (`InvisibleOperator(A, B)`), so `AB = CD` arrives
  as an ordinary equation;
- an **angle** `∠ABC` is the symbol `angle_ABC` (D97; `∠CBA` is the same
  symbol);
- a **triangle** `△ABC` is `Triangle(A, B, C)`, an unevaluated function;
- a **fact** `AB ∥ CD`, `AB ⊥ CD`, `△ABC ≅ △DEF`, `△ABC ~ △DEF` is a
  `FactValue`.

Two statements are the same claim when, after naming is canonicalised
(`BA` is `AB`; `∠CBA` is `∠ABC`):

- equalities/inequalities: `lhs − rhs` of one is a constant multiple of
  the other's (positive for an inequality, after turning `>` into `<`) —
  so `AB = CD`, `CD = BA` and `2AB = 2CD` are one claim;
- `∥` / `⊥`: the same unordered pair of lines;
- `≅` / `~`: the same vertex correspondence, in either order —
  `△ABC ≅ △DEF` is `△BCA ≅ △EFD` is `△DEF ≅ △ABC`, but not `△ABC ≅ △DFE`.
"""

from __future__ import annotations

from typing import Any

import sympy

from studyhelp.mathexpr.symbols import ANGLE_PREFIX
from studyhelp.mathexpr.values import FactKind, FactValue, MathValue, RelationValue, symbol

TRIANGLE = sympy.Function("Triangle")

FACT_GLYPHS: dict[FactKind, str] = {
    "parallel": "∥",
    "perpendicular": "⊥",
    "congruent": "≅",
    "similar": "~",
}
GLYPH_FACTS: dict[str, FactKind] = {glyph: kind for kind, glyph in FACT_GLYPHS.items()}
FACT_LATEX: dict[FactKind, str] = {
    "parallel": r"\parallel",
    "perpendicular": r"\perp",
    "congruent": r"\cong",
    "similar": r"\sim",
}
FACT_HEADS: dict[str, FactKind] = {
    "Parallel": "parallel",
    "Perpendicular": "perpendicular",
    "TildeFullEqual": "congruent",
    "Tilde": "similar",
}
"""Compute Engine 0.147 heads for `\\parallel`, `\\perp`, `\\cong`,
`\\sim` (verified, pinned in the contract fixture)."""
HEAD_OF_FACT: dict[FactKind, str] = {kind: head for head, kind in FACT_HEADS.items()}


def is_point(expr: Any) -> bool:
    return isinstance(expr, sympy.Symbol) and len(expr.name) == 1 and expr.name.isupper()


def is_geometric(value: MathValue) -> bool:
    """A statement about a figure: a fact, or a relation between segments
    or angles (as opposed to an algebra line like `2x = 7`)."""
    if isinstance(value, FactValue):
        return True
    if isinstance(value, RelationValue):
        names = {s.name for s in value.lhs.free_symbols | value.rhs.free_symbols}
        return any(n.startswith(ANGLE_PREFIX) or (len(n) == 1 and n.isupper()) for n in names)
    return False


def triangle(points: str) -> Any:
    if len(points) != 3 or not points.isalpha() or not points.isupper() or len(set(points)) != 3:
        raise ValueError(f"'{points}' is not a triangle name")
    return TRIANGLE(*(symbol(p) for p in points))


def triangle_points(expr: Any) -> str | None:
    if getattr(expr, "func", None) == TRIANGLE and all(is_point(a) for a in expr.args):
        return "".join(a.name for a in expr.args)
    return None


def segment_points(expr: Any) -> str | None:
    """`AB` for the product of exactly two distinct points, else None."""
    if isinstance(expr, sympy.Mul) and len(expr.args) == 2 and all(is_point(a) for a in expr.args):
        names = [a.name for a in expr.args]
        if names[0] != names[1]:
            return "".join(names)
    return None


def make_fact(kind: FactKind, lhs: Any, rhs: Any) -> FactValue:
    """Validate the sides for the fact's kind (fail closed)."""
    if kind in ("congruent", "similar"):
        if triangle_points(lhs) is None or triangle_points(rhs) is None:
            raise ValueError(f"'{FACT_GLYPHS[kind]}' compares two triangles, like △ABC")
    elif not all(segment_points(side) is not None or is_point(side) for side in (lhs, rhs)):
        raise ValueError(f"'{FACT_GLYPHS[kind]}' compares two lines, like AB")
    return FactValue(kind=kind, lhs=lhs, rhs=rhs)


# --- statement equivalence ------------------------------------------------------


def _canonical(expr: Any) -> Any:
    """Evaluated, with every segment renamed to a sorted `seg_AB` symbol
    (so `BA` is `AB`, and a segment never multiplies out into points)."""
    if isinstance(expr, sympy.Mul):
        args = list(expr.args)
        points = [a for a in args if is_point(a)]
        if len(points) == 2 and points[0] != points[1]:
            rest = [_canonical(a) for a in args if not is_point(a)]
            seg = symbol("seg_" + "".join(sorted(p.name for p in points)))
            return sympy.Mul(*rest, seg)
        return sympy.Mul(*(_canonical(a) for a in args))
    if isinstance(expr, sympy.conjugate):
        return _canonical(expr.args[0])  # \overline{AB} is the segment AB
    if expr.args and getattr(expr, "func", None) != TRIANGLE:
        return expr.func(*(_canonical(a) for a in expr.args))
    return expr


def _relation_form(value: RelationValue) -> tuple[str, Any]:
    """`(op, d)` with `d = lhs − rhs` and `>`/`>=` turned into `<`/`<=`."""
    lhs, rhs = _canonical(value.lhs), _canonical(value.rhs)
    if value.op in (">", ">="):
        return ("<" if value.op == ">" else "<="), sympy.expand(rhs - lhs)
    return value.op, sympy.expand(lhs - rhs)


def _same_relation(a: RelationValue, b: RelationValue) -> bool:
    op_a, d_a = _relation_form(a)
    op_b, d_b = _relation_form(b)
    if op_a != op_b:
        return False
    if d_a == 0 or d_b == 0:
        # Identities (`AC = CA`, a common side) are only the same claim
        # about the same thing — `AB = AB` is not `AC = CA`.
        return bool(d_a == 0 and d_b == 0) and _canonical(a.lhs) == _canonical(b.lhs)
    try:
        ratio = sympy.simplify(d_a / d_b)
    except (TypeError, ValueError, ArithmeticError):
        return False
    if not ratio.is_number or ratio == 0:
        return False
    return bool(ratio > 0) if op_a in ("<", "<=") else True


def _correspondence(lhs: Any, rhs: Any) -> frozenset[tuple[str, str]]:
    left, right = triangle_points(lhs), triangle_points(rhs)
    assert left is not None and right is not None
    return frozenset(zip(left, right, strict=True))


def _line_key(expr: Any) -> Any:
    return _canonical(expr)


def _same_fact(a: FactValue, b: FactValue) -> bool:
    if a.kind != b.kind:
        return False
    if a.kind in ("congruent", "similar"):
        pairs = _correspondence(a.lhs, a.rhs)
        return pairs in (_correspondence(b.lhs, b.rhs), _correspondence(b.rhs, b.lhs))
    return {_line_key(a.lhs), _line_key(a.rhs)} == {_line_key(b.lhs), _line_key(b.rhs)}


def statements_equivalent(a: MathValue, b: MathValue) -> bool:
    """Do `a` and `b` state the same geometric claim? (Never raises.)"""
    if isinstance(a, FactValue) and isinstance(b, FactValue):
        return _same_fact(a, b)
    if isinstance(a, RelationValue) and isinstance(b, RelationValue):
        return _same_relation(a, b)
    return False


def same_triangles_other_correspondence(a: MathValue, b: MathValue) -> bool:
    """`△ABC ≅ △CDA` against `△ABC ≅ △ACD`: the right two triangles with
    the vertices matched up wrongly — the classic correspondence error,
    decidable without knowing the figure."""
    if not (isinstance(a, FactValue) and isinstance(b, FactValue)):
        return False
    if a.kind != b.kind or a.kind not in ("congruent", "similar"):
        return False
    sets_a = {frozenset(triangle_points(a.lhs) or ""), frozenset(triangle_points(a.rhs) or "")}
    sets_b = {frozenset(triangle_points(b.lhs) or ""), frozenset(triangle_points(b.rhs) or "")}
    return sets_a == sets_b and not _same_fact(a, b)
