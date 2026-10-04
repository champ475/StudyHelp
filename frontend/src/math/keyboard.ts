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

export const KEYBOARD_LAYOUTS = ["numeric", SCHOOL_LAYOUT, "greek", "alphabetic"];

export const EXTRA_SHORTCUTS: Record<string, string> = {
  cosec: "\\operatorname{cosec}",
  deg: "^{\\circ}",
  angle: "\\angle",
};
