// MathLive configuration for Classes 6-12 (ARCHITECTURE.md D97): what a
// student can TYPE. A school layer (trig, inverse trig in NCERT's sin⁻¹
// notation, cosec, degrees, angles, roots, fractions, comparisons) sits
// next to MathLive's own numeric, Greek and alphabetic layers, and typed
// shortcuts cover the words NCERT uses that MathLive doesn't know
// ("cosec", "deg"). Greek names typed as words ("theta", "omega") are
// MathLive's built-in shortcuts already.

export const SCHOOL_LAYOUT = {
  label: "sin θ °",
  tooltip: "Trigonometry, angles and symbols",
  rows: [
    ["\\sin", "\\cos", "\\tan", "\\operatorname{cosec}", "\\sec", "\\cot"],
    [
      { latex: "\\sin^{-1}", label: "sin⁻¹" },
      { latex: "\\cos^{-1}", label: "cos⁻¹" },
      { latex: "\\tan^{-1}", label: "tan⁻¹" },
      { latex: "^{\\circ}", label: "°" },
      "\\pi",
      "\\theta",
    ],
    ["\\angle", "\\sqrt{#0}", "\\sqrt[#0]{#0}", "\\frac{#0}{#0}", "#@^{#0}", "|#0|"],
    ["\\alpha", "\\beta", "\\gamma", "\\le", "\\ge", "\\ne"],
  ],
};

// Proof notation (Classes 9-10, ARCHITECTURE.md D102) and Class 11-12
// objects (D105/D106): parallel, perpendicular, triangle, congruent,
// similar; matrix templates; unit vectors; the imaginary unit.
export const ADVANCED_LAYOUT = {
  label: "∥ △ [ ] î",
  tooltip: "Proofs, matrices, vectors and complex numbers",
  rows: [
    [
      { latex: "\\parallel", label: "∥" },
      { latex: "\\perp", label: "⊥" },
      { latex: "\\triangle", label: "△" },
      { latex: "\\cong", label: "≅" },
      { latex: "\\sim", label: "~" },
      "\\angle",
    ],
    [
      { latex: "\\begin{bmatrix}#0 & #0\\\\ #0 & #0\\end{bmatrix}", label: "[2×2]" },
      {
        latex: "\\begin{bmatrix}#0 & #0 & #0\\\\ #0 & #0 & #0\\\\ #0 & #0 & #0\\end{bmatrix}",
        label: "[3×3]",
      },
      { latex: "\\hat{i}", label: "î" },
      { latex: "\\hat{j}", label: "ĵ" },
      { latex: "\\hat{k}", label: "k̂" },
      { latex: "i", label: "i" },
    ],
  ],
};

// Calculus and the quadratic formula (Classes 11-12, ARCHITECTURE.md D108),
// in the spirit of integral-calculator.com: each key inserts a template
// whose limits, point and variable are their own boxes (MathLive
// placeholders, Tab moves between them), so a student fills in
// "from 0 to 1" without typing any notation. The editor sends the result
// as structured MathJSON (`Integrate(f, Tuple(x, 0, 1))`, `Limit(...)`),
// never as text to parse (D12).
export const CALCULUS_LAYOUT = {
  label: "∫ lim ±",
  tooltip: "Integrals, derivatives, limits, sums and ±",
  rows: [
    [
      { latex: "\\int #0\\,\\mathrm{d}#?", label: "∫ dx", tooltip: "Indefinite integral" },
      {
        latex: "\\int_{#?}^{#?} #0\\,\\mathrm{d}#?",
        label: "∫ₐᵇ dx",
        tooltip: "Definite integral: fill in the lower and upper limits",
      },
      { latex: "\\frac{\\mathrm{d}}{\\mathrm{d}#?}\\left(#0\\right)", label: "d/dx", tooltip: "Derivative" },
      { latex: "\\lim_{#?\\to #?} #0", label: "lim", tooltip: "Limit: fill in the variable and the point" },
      { latex: "\\sum_{#?=#?}^{#?} #0", label: "Σ", tooltip: "Sum: fill in the index and its limits" },
    ],
    [
      { latex: "\\pm", label: "±", tooltip: "Plus or minus: x = (5 ± √13)/2 gives both roots" },
      {
        // Explicit · and brackets: filled-in numbers must never juxtapose
        // into one number (4·1·6, not "416"), and −(−5) must stay a product.
        latex: "\\frac{-\\left(#?\\right)\\pm\\sqrt{\\left(#?\\right)^2-4\\cdot#?\\cdot#?}}{2\\cdot#?}",
        label: "(−b±√…)/2a",
        tooltip: "Quadratic formula template",
      },
      "\\infty",
      { latex: "e^{#0}", label: "eˣ" },
      "\\ln",
      { latex: "\\log_{#?}#0", label: "logₐ" },
    ],
  ],
};

export const KEYBOARD_LAYOUTS = [
  "numeric",
  SCHOOL_LAYOUT,
  ADVANCED_LAYOUT,
  CALCULUS_LAYOUT,
  "greek",
  "alphabetic",
];

export const EXTRA_SHORTCUTS: Record<string, string> = {
  cosec: "\\operatorname{cosec}",
  deg: "^{\\circ}",
  angle: "\\angle",
  parallel: "\\parallel",
  perp: "\\perp",
  cong: "\\cong",
  triangle: "\\triangle",
  ihat: "\\hat{i}",
  jhat: "\\hat{j}",
  khat: "\\hat{k}",
};
