// Classes 6-12 solving flow (ARCHITECTURE.md D87/D91): a math node gets the
// MathLive editor, the committed line is sent as non-canonical MathJSON
// with the previous line, a valid unauthored line locks without advancing,
// and locked math lines render with KaTeX.
import { act, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as client from "../api/client";
import type { PublicProblem, SseEventPayload } from "../types";
import { ProblemSolver } from "./ProblemSolver";

vi.mock("mathlive", () => ({}));

const PROBLEM: PublicProblem = {
  problem_id: "c07-lin-1",
  ncert_ref: { class: 7, chapter: 4, chapter_title: "Simple Equations", topic: "c07.simple_equations" },
  ncert_ref_legacy: null,
  display_label: "Solve 2x + 3 = 7",
  given: { start: "2x + 3 = 7" },
  step_graph: [
    { step_id: "s1", type: "equation_line", next: ["s2"], hint: "Isolate the x term.", input_mode: "math", check_kind: "equation" },
    { step_id: "s2", type: "equation_line", next: [], hint: "Solve for x.", input_mode: "math", check_kind: "equation" },
  ],
  alt_paths: [],
};

function stream(events: SseEventPayload[]) {
  return (async function* () {
    for (const e of events) yield e;
  })();
}

function typeInEditor(latex: string) {
  const field = document.querySelector("math-field") as HTMLElement & { value: string };
  expect(field).not.toBeNull();
  act(() => {
    field.value = latex;
    field.dispatchEvent(new Event("input"));
  });
  act(() => {
    field.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
  });
}

describe("ProblemSolver on an engine (Class 6-12) problem", () => {
  it("submits MathJSON, locks an intermediate line, then advances on a milestone", async () => {
    vi.spyOn(client, "fetchProblem").mockResolvedValue(PROBLEM);
    const submit = vi
      .spyOn(client, "submitStep")
      .mockImplementationOnce(() =>
        stream([
          {
            event: "verdict",
            data: {
              is_valid: true,
              matched_step_id: null,
              confidence: 1,
              error_signal: { kind: "none", discrepant_fields: [], nearest_matched_step_id: null, note: "valid_intermediate_line" },
            },
          },
          {
            event: "turn_complete",
            data: {
              dialogue_event: "no_action",
              turn_count: 0,
              expects_retry: false,
              message: null,
              pipeline_confidence: { verify: 1, classify: null, textbook_lookup: null, decide: null, generate: null },
              diagram_hint: false,
              diagram_hint_reveal_answer: null,
            },
          },
        ]),
      )
      .mockImplementationOnce(() =>
        stream([
          { event: "verdict", data: { is_valid: true, matched_step_id: "s1", confidence: 1, error_signal: null } },
        ]),
      );

    render(<ProblemSolver sessionId="sess" problemId="c07-lin-1" />);
    await waitFor(() => expect(screen.getByText("Solve 2x + 3 = 7")).toBeInTheDocument());

    typeInEditor("4x+6=14");
    await waitFor(() => expect(submit).toHaveBeenCalledTimes(1));
    const first = submit.mock.calls[0]?.[1];
    expect(first?.student_step).toEqual({
      step_type: "math_line",
      fields: {
        latex: "4x+6=14",
        mathjson: ["Equal", ["Add", ["InvisibleOperator", 4, "x"], 6], 14],
      },
    });
    expect(first?.previous_line).toBeNull();
    await waitFor(() => expect(screen.getByText("That line is correct — keep going.")).toBeInTheDocument());
    expect(screen.getByText("Steps completed: 0")).toBeInTheDocument();
    expect(document.querySelectorAll(".free-text-input.locked.math .katex").length).toBe(1);

    typeInEditor("2x=4");
    await waitFor(() => expect(submit).toHaveBeenCalledTimes(2));
    const second = submit.mock.calls[1]?.[1];
    expect(second?.previous_line).toEqual(first?.student_step.fields);
    await waitFor(() => expect(screen.getByText("Steps completed: 1")).toBeInTheDocument());
    expect(document.querySelectorAll(".free-text-input.locked.math").length).toBe(2);
  });
});
