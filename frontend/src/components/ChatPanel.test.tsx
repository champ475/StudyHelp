import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ChatPanel, type ChatMessage } from "./ChatPanel";
import type { PublicProblem } from "../types";

const testProblem: PublicProblem = {
  problem_id: "p1",
  ncert_ref: { class: 5, chapter: 2, chapter_title: "Fractions", topic: "fractions_addition" },
  ncert_ref_legacy: null,
  display_label: "Test problem",
  given: {},
  step_graph: [],
  alt_paths: [],
};

describe("ChatPanel confidence display (ARCHITECTURE.md D85)", () => {
  it("renders a chip for every stage that ran, out of 100", () => {
    const messages: ChatMessage[] = [
      {
        id: "m1",
        text: "Let's look at this step again.",
        stepIndex: 0,
        confidence: {
          verify: 0.75,
          classify: 1.0,
          textbook_lookup: 0.42,
          decide: 1.0,
          generate: 1.0,
        },
      },
    ];
    render(<ChatPanel messages={messages} isThinking={false} problem={testProblem} />);

    expect(screen.getByText("75/100")).toBeInTheDocument();
    expect(screen.getByText("42/100")).toBeInTheDocument();
    // classify, decide, AND generate all round to 100/100 here -- three separate chips.
    expect(screen.getAllByText("100/100")).toHaveLength(3);
  });

  it("omits a chip entirely for a stage that did not run this turn (null, not 0)", () => {
    const messages: ChatMessage[] = [
      {
        id: "m1",
        text: "Nice work fixing that!",
        stepIndex: 0,
        isReflection: true,
        confidence: {
          verify: 1.0,
          classify: null,
          textbook_lookup: null,
          decide: null,
          generate: 1.0,
        },
      },
    ];
    render(<ChatPanel messages={messages} isThinking={false} problem={testProblem} />);

    expect(screen.getByText("Verify")).toBeInTheDocument();
    expect(screen.getByText("Generate")).toBeInTheDocument();
    expect(screen.queryByText("Classify")).not.toBeInTheDocument();
    expect(screen.queryByText("Textbook")).not.toBeInTheDocument();
    expect(screen.queryByText("Decide")).not.toBeInTheDocument();
  });

  it("renders no confidence strip at all when every stage is null", () => {
    const messages: ChatMessage[] = [
      {
        id: "m1",
        text: "Some message with no confidence data yet.",
        stepIndex: 0,
      },
    ];
    render(<ChatPanel messages={messages} isThinking={false} problem={testProblem} />);

    expect(screen.queryByLabelText("Pipeline confidence scores (dev/tester build)")).not.toBeInTheDocument();
  });

  it("labels the strip as a dev/tester-only artifact", () => {
    const messages: ChatMessage[] = [
      {
        id: "m1",
        text: "A message.",
        stepIndex: 0,
        confidence: { verify: 0.9, classify: null, textbook_lookup: null, decide: null, generate: null },
      },
    ];
    render(<ChatPanel messages={messages} isThinking={false} problem={testProblem} />);

    expect(screen.getByLabelText("Pipeline confidence scores (dev/tester build)")).toBeInTheDocument();
    expect(screen.getByText("Dev · confidence")).toBeInTheDocument();
  });
});
