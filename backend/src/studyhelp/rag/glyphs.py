"""Math-glyph normalisation for `pypdf` text (ARCHITECTURE.md D107).

The chapters the garble gate rejected (D98: Class 10 Ch 2 and 8, Class 12
Ch 2–4, Class 7 Ch 9) weren't losing information. Their "garble" is three
deterministic encodings that `pypdf` passes through unmapped:

1. **Adobe Symbol font codes in the private-use area** (U+F020–U+F0FE):
   the NCERT typesetting uses the Symbol font for operators and Greek, so
   `−` arrives as U+F02D, `=` as U+F03D, `θ` as U+F071 and `∠` as U+F0D0.
   The Symbol encoding is a fixed, published table, mapped here.
2. **Large-bracket pieces** (U+F8EB–U+F8FE in the Apple private-use range,
   and the Symbol font's own E6–FE pieces): a tall parenthesis or a matrix
   bracket is drawn as top / extension / bottom glyphs. Each top piece
   becomes one bracket and the rest are dropped, so a matrix reads as
   `[ 1 2 3 4 ]` rather than as twelve unreadable glyphs.
3. **U+0007 as a word space** (Class 7 *Geometric Twins*).

This is cheaper and more exact than an OCR-based extractor (Marker,
Nougat) for these books, whose PDFs carry real text: it needs no model
and no GPU — the dev machine has 7.7 GB of RAM and no GPU (TODO #3).
Detached sub- and superscripts (`x2` for x²) are a layout problem this
can't fix; they remain readable to the retriever and the tutor.
"""

from __future__ import annotations

# The published Adobe Symbol encoding, one row per range (fmt: compact).
# fmt: off
_SYMBOL_FONT: dict[int, str] = {
    0x20: " ", 0x21: "!", 0x22: "∀", 0x23: "#", 0x24: "∃", 0x25: "%", 0x26: "&",
    0x27: "∋", 0x28: "(", 0x29: ")", 0x2A: "*", 0x2B: "+", 0x2C: ",", 0x2D: "-",
    0x2E: ".", 0x2F: "/", 0x3A: ":", 0x3B: ";", 0x3C: "<", 0x3D: "=", 0x3E: ">",
    0x3F: "?", 0x40: "≅",
    0x41: "Α", 0x42: "Β", 0x43: "Χ", 0x44: "Δ", 0x45: "Ε", 0x46: "Φ", 0x47: "Γ",
    0x48: "Η", 0x49: "Ι", 0x4A: "ϑ", 0x4B: "Κ", 0x4C: "Λ", 0x4D: "Μ", 0x4E: "Ν",
    0x4F: "Ο", 0x50: "Π", 0x51: "Θ", 0x52: "Ρ", 0x53: "Σ", 0x54: "Τ", 0x55: "Υ",
    0x56: "ς", 0x57: "Ω", 0x58: "Ξ", 0x59: "Ψ", 0x5A: "Ζ", 0x5B: "[", 0x5C: "∴",
    0x5D: "]", 0x5E: "⊥", 0x5F: "_", 0x60: "",
    0x61: "α", 0x62: "β", 0x63: "χ", 0x64: "δ", 0x65: "ε", 0x66: "φ", 0x67: "γ",
    0x68: "η", 0x69: "ι", 0x6A: "ϕ", 0x6B: "κ", 0x6C: "λ", 0x6D: "μ", 0x6E: "ν",
    0x6F: "ο", 0x70: "π", 0x71: "θ", 0x72: "ρ", 0x73: "σ", 0x74: "τ", 0x75: "υ",
    0x76: "ϖ", 0x77: "ω", 0x78: "ξ", 0x79: "ψ", 0x7A: "ζ", 0x7B: "{", 0x7C: "|",
    0x7D: "}", 0x7E: "~",
    0xA1: "ϒ", 0xA2: "′", 0xA3: "≤", 0xA4: "/", 0xA5: "∞", 0xA6: "ƒ", 0xA7: "♣",
    0xA8: "♦", 0xA9: "♥", 0xAA: "♠", 0xAB: "↔", 0xAC: "←", 0xAD: "↑", 0xAE: "→",
    0xAF: "↓", 0xB0: "°", 0xB1: "±", 0xB2: "″", 0xB3: "≥", 0xB4: "×", 0xB5: "∝",
    0xB6: "∂", 0xB7: "•", 0xB8: "÷", 0xB9: "≠", 0xBA: "≡", 0xBB: "≈", 0xBC: "…",
    0xBD: "", 0xBE: "", 0xBF: "↵", 0xC0: "ℵ", 0xC1: "ℑ", 0xC2: "ℜ", 0xC3: "℘",
    0xC4: "⊗", 0xC5: "⊕", 0xC6: "∅", 0xC7: "∩", 0xC8: "∪", 0xC9: "⊃", 0xCA: "⊇",
    0xCB: "⊄", 0xCC: "⊂", 0xCD: "⊆", 0xCE: "∈", 0xCF: "∉", 0xD0: "∠", 0xD1: "∇",
    0xD2: "®", 0xD3: "©", 0xD4: "™", 0xD5: "∏", 0xD6: "√", 0xD7: "·", 0xD8: "¬",
    0xD9: "∧", 0xDA: "∨", 0xDB: "⇔", 0xDC: "⇐", 0xDD: "⇑", 0xDE: "⇒", 0xDF: "⇓",
    0xE0: "◊", 0xE1: "⟨", 0xE2: "®", 0xE3: "©", 0xE4: "™", 0xE5: "∑",
    # Large-bracket pieces: one bracket per top piece, extensions dropped.
    0xE6: "(", 0xE7: "", 0xE8: "", 0xE9: "[", 0xEA: "", 0xEB: "", 0xEC: "{",
    0xED: "", 0xEE: "", 0xEF: "",
    0xF1: "⟩", 0xF2: "∫", 0xF3: "∫", 0xF4: "", 0xF5: "",
    0xF6: ")", 0xF7: "", 0xF8: "", 0xF9: "]", 0xFA: "", 0xFB: "", 0xFC: "}",
    0xFD: "", 0xFE: "",
}
# fmt: on
for _digit in range(0x30, 0x3A):
    _SYMBOL_FONT[_digit] = chr(_digit)

# fmt: off
_APPLE_BRACKETS: dict[int, str] = {
    0xF8E5: "", 0xF8E6: "|", 0xF8E7: "",
    0xF8EB: "(", 0xF8EC: "", 0xF8ED: "",
    0xF8EE: "[", 0xF8EF: "", 0xF8F0: "",
    0xF8F1: "{", 0xF8F2: "", 0xF8F3: "", 0xF8F4: "", 0xF8F5: "",
    0xF8F6: ")", 0xF8F7: "", 0xF8F8: "",
    0xF8F9: "]", 0xF8FA: "", 0xF8FB: "",
    0xF8FC: "}", 0xF8FD: "", 0xF8FE: "",
}

# fmt: on

TRANSLATION: dict[int, str] = {
    **{0xF000 + code: text for code, text in _SYMBOL_FONT.items()},
    **_APPLE_BRACKETS,
    0x07: " ",
}


def normalize_math_glyphs(text: str) -> str:
    return text.translate(TRANSLATION)
