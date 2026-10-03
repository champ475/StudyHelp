// Cross-stack contract (ARCHITECTURE.md D96): the MathJSON this frontend
// sends must be exactly what the backend's converter was tested against.
// The backend fixture was captured from this same library; if a
// Compute Engine upgrade changes its output, this test fails here first.
import { describe, expect, it } from "vitest";
import samples from "../../../backend/tests/unit/mathexpr/fixtures/compute_engine_0_147_samples.json";
import { splitMath } from "./latex";
import { latexToMathJson } from "./mathjson";

const fixture = samples as { samples: { latex: string; mathjson: unknown }[] };

describe("latexToMathJson", () => {
  it.each(fixture.samples.map((s) => [s.latex, s.mathjson] as const))(
    "%s matches the backend's pinned payload",
    async (latex, expected) => {
      expect(await latexToMathJson(latex)).toEqual(expected);
    },
  );

  it("keeps the literal (non-canonical) form", async () => {
    expect(await latexToMathJson("\\frac{4}{6}")).toEqual(["Divide", 4, 6]);
  });
});

describe("splitMath", () => {
  it("separates inline LaTeX from prose", () => {
    expect(splitMath("Look at $x^2$ and $\\frac{1}{2}$.")).toEqual([
      { kind: "text", value: "Look at " },
      { kind: "math", value: "x^2" },
      { kind: "text", value: " and " },
      { kind: "math", value: "\\frac{1}{2}" },
      { kind: "text", value: "." },
    ]);
  });

  it("leaves text without math untouched", () => {
    expect(splitMath("Count the tens again.")).toEqual([
      { kind: "text", value: "Count the tens again." },
    ]);
  });
});
