"""One table of named math symbols — Greek letters and their glyphs, LaTeX
commands and Compute Engine names — shared by both parsers, the
renderers and the leakage filter, so θ typed in the editor, `\\theta` in
an LLM draft and `theta` in an authored milestone are the same symbol
(ARCHITECTURE.md D97).

Compute Engine (0.147) maps several plain Greek letters to *named
constants or functions* in non-canonical output: `\\gamma` → `EulerGamma`,
`\\varphi` → `GoldenRatio`, `\\zeta` → `Zeta`, `\\varepsilon` →
`epsilonSymbol`, `\\vartheta` → `thetaSymbol`, `\\Pi` → `CapitalPi`
(verified). In school maths every one of those is a variable (an angle,
a constant of proportionality), so `CE_ALIASES` maps them back to the
letter. π stays the constant (`\\pi` → `Pi`).
"""

from __future__ import annotations

LOWER_GREEK: tuple[str, ...] = (
    "alpha",
    "beta",
    "gamma",
    "delta",
    "epsilon",
    "zeta",
    "eta",
    "theta",
    "iota",
    "kappa",
    "lambda",
    "mu",
    "nu",
    "xi",
    "rho",
    "sigma",
    "tau",
    "upsilon",
    "phi",
    "chi",
    "psi",
    "omega",
)
"""Every lowercase Greek letter used as a variable (π excluded: constant;
omicron excluded: indistinguishable from o)."""

UPPER_GREEK: tuple[str, ...] = (
    "Gamma",
    "Delta",
    "Theta",
    "Lambda",
    "Xi",
    "Sigma",
    "Phi",
    "Psi",
    "Omega",
    "CapitalPi",
)
"""Uppercase Greek letters that differ from Latin capitals. Capital pi's
symbol name is `CapitalPi` (Compute Engine's own) so it can never collide
with the constant π."""

GREEK_NAMES: frozenset[str] = frozenset(LOWER_GREEK + UPPER_GREEK)

_GLYPHS: dict[str, str] = {
    "alpha": "α",
    "beta": "β",
    "gamma": "γ",
    "delta": "δ",
    "epsilon": "ε",
    "zeta": "ζ",
    "eta": "η",
    "theta": "θ",
    "iota": "ι",
    "kappa": "κ",
    "lambda": "λ",
    "mu": "μ",
    "nu": "ν",
    "xi": "ξ",
    "rho": "ρ",
    "sigma": "σ",
    "tau": "τ",
    "upsilon": "υ",
    "phi": "φ",
    "chi": "χ",
    "psi": "ψ",
    "omega": "ω",
    "Gamma": "Γ",
    "Delta": "Δ",
    "Theta": "Θ",
    "Lambda": "Λ",
    "Xi": "Ξ",
    "Sigma": "Σ",
    "Phi": "Φ",
    "Psi": "Ψ",
    "Omega": "Ω",
    "CapitalPi": "Π",
}

UNICODE_TO_NAME: dict[str, str] = {glyph: name for name, glyph in _GLYPHS.items()}
UNICODE_TO_NAME.update({"ϕ": "phi", "ϑ": "theta", "ϵ": "epsilon", "ς": "sigma"})

LATEX_COMMAND: dict[str, str] = {name: "\\" + name for name in LOWER_GREEK + UPPER_GREEK}
LATEX_COMMAND["CapitalPi"] = "\\Pi"

CE_ALIASES: dict[str, str] = {
    "EulerGamma": "gamma",
    "GoldenRatio": "phi",
    "Zeta": "zeta",
    "epsilonSymbol": "epsilon",
    "thetaSymbol": "theta",
    "varphi": "phi",
    "vartheta": "theta",
    "varepsilon": "epsilon",
    "varsigma": "sigma",
    "varrho": "rho",
}
"""Compute Engine (and LaTeX variant-glyph) names that are really just a
Greek letter used as a variable."""


def canonical_greek(name: str) -> str | None:
    """`theta`/`θ`/`vartheta`/`thetaSymbol` → `theta`; `None` if not Greek."""
    if name in GREEK_NAMES:
        return name
    if name in CE_ALIASES:
        return CE_ALIASES[name]
    if name in UNICODE_TO_NAME:
        return UNICODE_TO_NAME[name]
    return None


def glyph(name: str) -> str:
    return _GLYPHS.get(name, name)


# --- named angles -----------------------------------------------------------
# Class 6+ geometry answers are written `∠ABC = 60°`. An angle name is a
# symbol (`angle_ABC`), so it can be solved for, compared and rendered like
# any variable; `∠ABC` and `∠CBA` are the same angle.

ANGLE_PREFIX = "angle_"


def angle_symbol_name(points: str) -> str:
    if not 1 <= len(points) <= 3 or not points.isalpha() or not points.isupper():
        raise ValueError(f"'{points}' is not an angle name")
    if len(points) == 3 and points[2] < points[0]:
        points = points[::-1]  # ∠CBA is ∠ABC
    return ANGLE_PREFIX + points


def angle_points(name: str) -> str | None:
    return name[len(ANGLE_PREFIX) :] if name.startswith(ANGLE_PREFIX) else None


UNIT_VECTORS: dict[str, str] = {"ihat": "i", "jhat": "j", "khat": "k"}
"""Unit vectors î, ĵ, k̂ (Class 12 Vector Algebra, D106): the editor sends
`\\hat{i}` as `OverHat("i")`; they are ordinary symbols to the CAS, so
`2î + 3ĵ` is compared like any linear expression."""
UNIT_VECTOR_GLYPHS: dict[str, str] = {"ihat": "î", "jhat": "ĵ", "khat": "k\u0302"}
