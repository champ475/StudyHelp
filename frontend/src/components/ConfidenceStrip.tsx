// Dev/tester-only pipeline-transparency overlay (ARCHITECTURE.md D85,
// narrowing D84's original "never shown" scope for this build). Renders
// one chip per pipeline stage that actually ran this turn — a `null`
// stage (didn't run) is omitted entirely rather than shown as "0/100",
// which would misrepresent "no attempt was made" as "ran and failed".
// Must be revisited before any real student-facing pilot (see D85).

import type { PipelineConfidence } from "../types";

const STAGE_LABELS: Record<keyof PipelineConfidence, string> = {
  verify: "Verify",
  classify: "Classify",
  textbook_lookup: "Textbook",
  decide: "Decide",
  generate: "Generate",
};

const STAGE_ORDER = Object.keys(STAGE_LABELS) as (keyof PipelineConfidence)[];

function scoreBand(score: number): "high" | "medium" | "low" {
  if (score >= 80) return "high";
  if (score >= 50) return "medium";
  return "low";
}

interface ConfidenceStripProps {
  confidence: PipelineConfidence;
}

export function ConfidenceStrip({ confidence }: ConfidenceStripProps) {
  const stages = STAGE_ORDER.filter((key) => confidence[key] !== null);
  if (stages.length === 0) return null;

  return (
    <div className="confidence-strip" aria-label="Pipeline confidence scores (dev/tester build)">
      <span className="confidence-strip-tag">Dev · confidence</span>
      <div className="confidence-chips">
        {stages.map((key) => {
          const raw = confidence[key];
          if (raw === null) return null;
          const score = Math.round(raw * 100);
          return (
            <span
              key={key}
              className={`confidence-chip confidence-${scoreBand(score)}`}
              title={`${STAGE_LABELS[key]} stage confidence: ${score}/100`}
            >
              <span className="confidence-chip-label">{STAGE_LABELS[key]}</span>
              <span className="confidence-chip-score">{score}/100</span>
            </span>
          );
        })}
      </div>
    </div>
  );
}
