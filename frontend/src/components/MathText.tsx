// Renders text that may contain inline LaTeX between single dollar signs
// (`$\frac{3}{4}$`) — what the Classes 6-12 tutor prompt asks the model to
// write (backend llm/prompts.py rule 12, ARCHITECTURE.md D89). Only ever
// given text that already cleared the leakage/readability gates (D30): this
// is presentation, never a new channel for content.
//
// KaTeX runs with `throwOnError: false` and `trust: false`, so a malformed
// or hostile span renders as plain red text instead of throwing or
// executing anything.

import "katex/dist/katex.min.css";
import { renderLatex, splitMath } from "../math/latex";

export function MathText({ text }: { text: string }) {
  return (
    <>
      {splitMath(text).map((segment, i) =>
        segment.kind === "text" ? (
          <span key={i}>{segment.value}</span>
        ) : (
          <span
            key={i}
            className="math-inline"
            // KaTeX output, with trust disabled — no user HTML passes through.
            dangerouslySetInnerHTML={{ __html: renderLatex(segment.value) }}
          />
        ),
      )}
    </>
  );
}

export function MathLine({ latex }: { latex: string }) {
  return (
    <span className="math-line" dangerouslySetInnerHTML={{ __html: renderLatex(latex) }} />
  );
}
