// The on-screen keyboard (ARCHITECTURE.md D97/D102/D106/D108): every layer
// is offered, and the calculus templates put limits, points and variables
// in their own boxes so nothing has to be typed as notation.
import { describe, expect, it } from "vitest";
import { ADVANCED_LAYOUT, CALCULUS_LAYOUT, EXTRA_SHORTCUTS, KEYBOARD_LAYOUTS, SCHOOL_LAYOUT } from "./keyboard";

type Key = string | { latex: string; label?: string };
const latexOf = (key: Key) => (typeof key === "string" ? key : key.latex);
const keys = (layout: { rows: Key[][] }) => layout.rows.flat().map(latexOf);

describe("keyboard layers", () => {
  it("offers school, advanced and calculus layers next to MathLive's own", () => {
    expect(KEYBOARD_LAYOUTS).toContain(SCHOOL_LAYOUT);
    expect(KEYBOARD_LAYOUTS).toContain(ADVANCED_LAYOUT);
    expect(KEYBOARD_LAYOUTS).toContain(CALCULUS_LAYOUT);
  });

  it("gives the definite integral, limit and sum their limit boxes", () => {
    const calculus = keys(CALCULUS_LAYOUT);
    const definite = calculus.find((k) => k.startsWith("\\int_"));
    expect(definite).toBe("\\int_{#?}^{#?} #0\\,\\mathrm{d}#?");
    expect(calculus.find((k) => k.startsWith("\\lim"))).toBe("\\lim_{#?\\to #?} #0");
    expect(calculus.find((k) => k.startsWith("\\sum"))).toBe("\\sum_{#?=#?}^{#?} #0");
    expect(calculus).toContain("\\pm");
  });

  it("keeps filled-in numbers apart in the quadratic formula template", () => {
    const formula = keys(CALCULUS_LAYOUT).find((k) => k.includes("\\pm\\sqrt"));
    expect(formula).toContain("4\\cdot#?\\cdot#?");
    expect(formula).toContain("2\\cdot#?");
  });

  it("has typed shortcuts for proof and vector symbols", () => {
    expect(EXTRA_SHORTCUTS.parallel).toBe("\\parallel");
    expect(EXTRA_SHORTCUTS.ihat).toBe("\\hat{i}");
  });
});
