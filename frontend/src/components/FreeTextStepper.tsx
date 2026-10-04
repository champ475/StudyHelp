// Free-text step input (ARCHITECTURE.md D41, superseding D12/D32's
// structured-widget default project-wide): one text box per step instead
// of a math-aware structured widget, universal across every topic. Each
// already-accepted step renders as a locked, read-only box; the one active
// box is where the student types the *next* step. Committing it (Enter, or
// the "Next step" button) is the moment verification happens — "mistake
// checking happens when I move to next step" — and a wrong submission
// keeps the box open (re-editable, re-verified on retry).
//
// UI order matches the real event order (CLAUDE.md Bug4), not "all steps,
// then all explanations": each step block is immediately followed by the
// tutor messages that responded to attempts at that step
// (`messagesByStepIndex[i]`, keyed by `ChatMessage.stepIndex`) before the
// next step block. A retry re-uses the same active box rather than opening
// a new one, so a second wrong attempt at the same step just appends
// another message below the block that's already there.
//
// Topic-agnostic by construction: the only per-topic content is `hint`,
// which the backend supplies per step type (PublicStepNode.hint, sourced
// from that step type's seed-authored `step_types.description`) — this
// component never hardcodes a topic's shape.

import { ChatPanel, type ChatMessage } from "./ChatPanel";
import { MathLine } from "./MathText";
import { MathStepInput } from "./MathStepInput";
import type { PublicProblem } from "../types";

export type LineMode = "text" | "math" | "proof";

interface FreeTextStepperProps {
  lockedTexts: string[];
  activeText: string;
  onActiveTextChange: (text: string) => void;
  onCommit: () => void;
  disabled: boolean;
  solved: boolean;
  hint?: string;
  messagesByStepIndex?: ChatMessage[][];
  isThinking?: boolean;
  // Only threaded through to `ChatPanel` so a `showDiagram` message can
  // re-render the problem's own diagram — never used for anything else
  // here (this component stays topic-agnostic otherwise).
  problem: PublicProblem;
  // Classes 6-12 (ARCHITECTURE.md D87): the active line is a MathLive
  // editor when the frontier step is a math node; locked math lines render
  // with KaTeX. Both default to the Class 5 free-text behavior.
  inputMode?: LineMode;
  lockedModes?: LineMode[];
  // A `choice` node's options (visible by design): tapping one fills the
  // answer, "Next step" commits it — no typing (D13).
  choices?: string[] | null;
  // Structured proofs (D102): the closed reason list, the reason picked for
  // the active line, and each locked proof line's reason.
  reasons?: string[] | null;
  activeReason?: string;
  onReasonChange?: (reason: string) => void;
  lockedReasons?: (string | null)[];
}

export function FreeTextStepper({
  lockedTexts,
  activeText,
  onActiveTextChange,
  onCommit,
  disabled,
  solved,
  hint,
  messagesByStepIndex = [],
  isThinking = false,
  problem,
  inputMode = "text",
  lockedModes = [],
  choices = null,
  reasons = null,
  activeReason = "",
  onReasonChange,
  lockedReasons = [],
}: FreeTextStepperProps) {
  const isProof = inputMode === "proof";
  return (
    <div className="free-text-stepper">
      {lockedTexts.map((text, index) => (
        <div key={index} className="free-text-step-block">
          <div className="free-text-step locked">
            <span className="step-number">Step {index + 1}</span>
            {lockedModes[index] === "math" || lockedModes[index] === "proof" ? (
              <div className="free-text-input locked math" aria-label={`Step ${index + 1}`}>
                <MathLine latex={text} />
                {lockedReasons[index] && <span className="proof-reason">({lockedReasons[index]})</span>}
              </div>
            ) : (
              <input value={text} readOnly disabled className="free-text-input locked" />
            )}
            <span className="step-check" aria-label="Correct">
              ✓
            </span>
          </div>
          {messagesByStepIndex[index] && messagesByStepIndex[index].length > 0 && (
            <ChatPanel messages={messagesByStepIndex[index]} isThinking={false} problem={problem} />
          )}
        </div>
      ))}
      {!solved && (
        <div className="free-text-step-block">
          <div className="free-text-step active">
            {hint && <p className="step-hint">{hint}</p>}
            <div className="free-text-step-row">
              <span className="step-number">Step {lockedTexts.length + 1}</span>
              {inputMode === "math" || isProof ? (
                <MathStepInput
                  value={activeText}
                  onChange={onActiveTextChange}
                  onCommit={onCommit}
                  disabled={disabled}
                  ariaLabel={`Step ${lockedTexts.length + 1} input`}
                />
              ) : choices && choices.length > 0 ? (
                <div className="choice-row" role="radiogroup" aria-label={`Step ${lockedTexts.length + 1} input`}>
                  {choices.map((choice) => (
                    <button
                      key={choice}
                      type="button"
                      role="radio"
                      aria-checked={activeText === choice}
                      className={`choice-button${activeText === choice ? " selected" : ""}`}
                      onClick={() => onActiveTextChange(choice)}
                      disabled={disabled}
                    >
                      {choice}
                    </button>
                  ))}
                </div>
              ) : (
                <input
                  value={activeText}
                  onChange={(event) => onActiveTextChange(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      onCommit();
                    }
                  }}
                  disabled={disabled}
                  placeholder={hint || "Type this step"}
                  className="free-text-input"
                  aria-label={`Step ${lockedTexts.length + 1} input`}
                  autoFocus
                />
              )}
              {isProof && (
                <select
                  className="proof-reason-select"
                  value={activeReason}
                  onChange={(event) => onReasonChange?.(event.target.value)}
                  disabled={disabled}
                  aria-label={`Step ${lockedTexts.length + 1} reason`}
                >
                  <option value="">Reason…</option>
                  {(reasons ?? []).map((reason) => (
                    <option key={reason} value={reason}>
                      {reason}
                    </option>
                  ))}
                </select>
              )}
              <button
                type="button"
                className="submit-button"
                onClick={onCommit}
                disabled={disabled || !activeText.trim() || (isProof && !activeReason)}
              >
                Next step →
              </button>
            </div>
          </div>
          {((messagesByStepIndex[lockedTexts.length]?.length ?? 0) > 0 || isThinking) && (
            <ChatPanel
              messages={messagesByStepIndex[lockedTexts.length] ?? []}
              isThinking={isThinking}
              problem={problem}
            />
          )}
        </div>
      )}
    </div>
  );
}
