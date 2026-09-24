// Dev/tester-only pipeline-transparency overlay (ARCHITECTURE.md D85,
// narrowing D84's original "never shown" scope for this build). Renders
// one chip per pipeline stage that actually ran this turn — a `null`
// stage (didn't run) is omitted entirely rather than shown as "0/100",
// which would misrepresent "no attempt was made" as "ran and failed".
// Must be revisited before any real student-facing pilot (see D85).

// D86: a calibrated score is an estimate of P(stage output correct) from a
// labeled evaluation set; the tooltip shows its method, sample size and 95%
// interval. An uncalibrated (raw-signal) score is marked with "~" so it is
// never mistaken for a measured probability.

import type {
  PipelineConfidence,
  PipelineConfidenceDetail,
  StageConfidenceDetail,
} from "../types";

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
  detail?: PipelineConfidenceDetail;
}

function describe(label: string, score: number, d: StageConfidenceDetail | null | undefined): string {
  if (!d) return `${label} stage confidence: ${score}/100`;
  if (!d.calibrated) {
    return `${label}: ${score}/100 — raw signal (${d.signal}), not yet calibrated [${d.method}]`;
  }
  const ci =
    d.ci_low !== null && d.ci_high !== null
      ? `, 95% CI ${Math.round(d.ci_low * 100)}–${Math.round(d.ci_high * 100)}`
      : "";
  const n = d.n !== null ? `, n=${d.n}` : "";
  const pooled = d.fallback ? ", pooled estimate" : "";
  return `${label}: P(correct) ≈ ${score}/100${ci}${n}${pooled} — ${d.method} on ${d.signal}`;
}

export function ConfidenceStrip({ confidence, detail }: ConfidenceStripProps) {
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
          const stageDetail = detail?.[key];
          const uncalibrated = stageDetail ? !stageDetail.calibrated : false;
          return (
            <span
              key={key}
              className={`confidence-chip confidence-${scoreBand(score)}`}
              title={describe(STAGE_LABELS[key], score, stageDetail)}
            >
              <span className="confidence-chip-label">{STAGE_LABELS[key]}</span>
              <span className="confidence-chip-score">
                {uncalibrated ? "~" : ""}
                {score}/100
              </span>
            </span>
          );
        })}
      </div>
    </div>
  );
}
