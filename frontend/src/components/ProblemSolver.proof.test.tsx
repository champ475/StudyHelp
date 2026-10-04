// Structured two-column proofs (ARCHITECTURE.md D102): the active line is
// the statement editor plus a reason picker; the reason is submitted with
// the MathJSON, the given facts are listed, and a locked line shows its
// reason.
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as client from "../api/client";
import type { PublicProblem, SseEventPayload } from "../types";
import { ProblemSolver } from "./ProblemSolver";

vi.mock("mathlive", () => ({}));

const PROOF: PublicProblem = {
  problem_id: "c09-proof-1",
  ncert_ref: { class: 9, chapter: 12, chapter_title: "Quadrilaterals", topic: "c09.quadrilateral_proofs" },
  ncert_ref_legacy: null,
  display_label: "Prove that △ABC ≅ △CDA.",
  given: { facts: ["AB ∥ DC", "AD ∥ BC"], reasons: ["Given", "Alternate angles", "Common side", "ASA"] },
  step_graph: [
    { step_id: "s1", type: "proof_step", next: ["s3"], hint: "Write the next statement.", input_mode: "proof", check_kind: "proof_step" },
    { step_id: "s2", type: "proof_step", next: ["s3"], hint: "Write the next statement.", input_mode: "proof", check_kind: "proof_step" },
    { step_id: "s3", type: "proof_step", next: [], hint: "Write the next statement.", input_mode: "proof", check_kind: "proof_step" },
  ],
  alt_paths: [],
};

function stream(events: SseEventPayload[]) {
  return (async function* () {
    for (const e of events) yield e;
  })();
}

describe("ProblemSolver on a structured proof", () => {
  it("submits the statement with its reason and shows the reason once locked", async () => {
    vi.spyOn(client, "fetchProblem").mockResolvedValue(PROOF);
    const submit = vi
      .spyOn(client, "submitStep")
      .mockImplementationOnce(() =>
        stream([{ event: "verdict", data: { is_valid: true, matched_step_id: "s2", confidence: 1, error_signal: null } }]),
      );

    render(<ProblemSolver sessionId="sess" problemId="c09-proof-1" />);
    await waitFor(() => expect(screen.getByText("Prove that △ABC ≅ △CDA.")).toBeInTheDocument());
    expect(screen.getByText("AB ∥ DC")).toBeInTheDocument();

    const field = document.querySelector("math-field") as HTMLElement & { value: string };
    act(() => {
      field.value = "AC=CA";
      field.dispatchEvent(new Event("input"));
    });
    const next = screen.getByRole("button", { name: /Next step/ });
    expect(next).toBeDisabled(); // no reason picked yet

    fireEvent.change(screen.getByLabelText("Step 1 reason"), { target: { value: "Common side" } });
    expect(next).not.toBeDisabled();
    fireEvent.click(next);

    await waitFor(() => expect(submit).toHaveBeenCalledTimes(1));
    expect(submit.mock.calls[0]?.[1].student_step).toEqual({
      step_type: "proof_line",
      fields: {
        latex: "AC=CA",
        mathjson: ["Equal", ["InvisibleOperator", "A", "C"], ["InvisibleOperator", "C", "A"]],
        reason: "Common side",
      },
    });
    await waitFor(() => expect(screen.getByText("(Common side)")).toBeInTheDocument());
    expect(screen.getByText("Steps completed: 1")).toBeInTheDocument();
  });
});
