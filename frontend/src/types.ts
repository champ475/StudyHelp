// Mirrors backend/src/studyhelp/schemas/step_schema.py and verify.py.
// Kept as plain types (not generated) since the backend is the single
// source of truth for the schema shape and this project has one frontend
// consumer; revisit generating these from the OpenAPI schema if that
// stops being true.

// Mirrors the backend's PublicProblem/PublicStepNode (GET /problems/{id})
// — deliberately missing `expected_state` and `final_answer`. That's not
// an oversight: exposing them from a browser-reachable endpoint would let
// a student read every correct answer straight out of devtools, directly
// undermining the leakage filter (backend/.../api/routes/problems.py).
//
// `hint` is that step type's `step_types.description` (seed-authored,
// topic-agnostic) — what lets the universal `FreeTextStepper` show a
// meaningful placeholder for *any* topic's step type without this frontend
// knowing anything topic-specific (ARCHITECTURE.md D43).
export interface PublicStepNode {
  step_id: string;
  type: string;
  next: string[];
  hint: string;
  // Classes 6-12 engine nodes (ARCHITECTURE.md D87/D91): "math" renders the
  // MathLive editor and submits MathJSON; "text" is the Class 5 free-text
  // box (D41) and word answers. Optional so an older backend still works.
  // "proof" (D102): a structured-proof line — a statement in the editor
  // plus a reason picked from `given.reasons`.
  input_mode?: "text" | "math" | "proof";
  check_kind?: string | null;
  choices?: string[] | null;
}

// `chapter`/`chapter_title` are `null` for the 3 topics with no chapter in
// the current NCERT edition (ARCHITECTURE.md D82 — subtraction-with-
// borrowing, decimals, boxes/sketches). `ncert_ref_legacy` below (same
// shape, always fully populated when present) is what the picker falls
// back to display/group by for those problems.
export interface NcertRef {
  class: number;
  chapter: number | null;
  chapter_title: string | null;
  topic: string;
}

export interface PublicProblem {
  problem_id: string;
  ncert_ref: NcertRef;
  ncert_ref_legacy: NcertRef | null;
  display_label: string;
  given: Record<string, unknown>;
  step_graph: PublicStepNode[];
  alt_paths: { path_id: string; entry: string; note?: string | null }[];
}

// One row of the GET /problems catalog — thin on purpose (no step graph,
// no `given`) so the chapter/problem picker can list all ~140 problems
// without pulling every DAG.
export interface ProblemSummary {
  problem_id: string;
  ncert_ref: NcertRef;
  ncert_ref_legacy: NcertRef | null;
  display_label: string;
}

// Free-text input is universal across every topic (ARCHITECTURE.md D41,
// superseding D12/D32's structured-widget default) — the student never
// declares a step type; the backend verifier infers it from the DAG
// frontier by trying each reachable step type's grammar against the typed
// text (see any `verification/topics/<topic>/verifier.py`). `step_type`
// here is therefore always the fixed placeholder below; only `fields.text`
// carries real information.
export interface FreeTextStep {
  step_type: "free_text_step";
  fields: { text: string };
}

// Classes 6-12 (ARCHITECTURE.md D87): the MathLive editor's line as
// NON-canonical MathJSON (canonical form would reduce 4/6 and reorder
// terms, destroying the literal form the backend's form checks read).
// `latex` is display/logging only; the backend never parses it (D12).
export interface MathLineStep {
  step_type: "math_line";
  fields: { mathjson: unknown; latex: string };
}

// A structured-proof line (ARCHITECTURE.md D102): the statement from the
// editor plus a reason from the problem's closed `given.reasons` list.
export interface ProofLineStep {
  step_type: "proof_line";
  fields: { mathjson: unknown; latex: string; reason: string };
}

export type StudentStep = FreeTextStep | MathLineStep | ProofLineStep;

// --- verifier / pipeline response shapes -----------------------------------

export interface FieldDiscrepancy {
  field: string;
  expected: unknown;
  actual: unknown;
}

export interface ErrorSignal {
  kind: "field_mismatch" | "wrong_step_type" | "malformed" | "none";
  discrepant_fields: FieldDiscrepancy[];
  nearest_matched_step_id: string | null;
  note: string | null;
}

export interface VerifyResult {
  is_valid: boolean;
  matched_step_id: string | null;
  confidence: number;
  error_signal: ErrorSignal | null;
}

// An engine line accepted without reaching a milestone (a correct step the
// author never wrote, D91): locked as done, but the problem doesn't advance.
// A correct line that doesn't advance the problem: an unauthored valid
// transform (D91), or a proof line restating a given (D102).
export function isValidIntermediate(verdict: VerifyResult): boolean {
  const note = verdict.error_signal?.note;
  return verdict.is_valid && (note === "valid_intermediate_line" || note === "restated_given");
}

// A proof statement the verifier can't place (D102): passed through, never
// called wrong (D2), but not confirmed either.
export function isUnconfirmedLine(verdict: VerifyResult): boolean {
  return verdict.is_valid && verdict.error_signal?.note === "proof:unrecognised_statement";
}

export type DialogueEvent = "no_action" | "resolved" | "explaining" | "escalated";

// Per-stage pipeline-transparency confidence scores (ARCHITECTURE.md D84,
// surfaced to the frontend by D85 — dev/tester build only, see that
// entry's note on revisiting before any real pilot). Each value is the
// backend's own 0.0-1.0 float; the frontend converts to "out of 100" only
// at render time (ConfidenceStrip), never stored pre-scaled. `null` means
// that stage did not run this turn at all — distinct from a real low
// score, and must be rendered as "not run", never as "0".
export interface PipelineConfidence {
  verify: number | null;
  classify: number | null;
  textbook_lookup: number | null;
  decide: number | null;
  generate: number | null;
}

// ARCHITECTURE.md D86: every score is a calibrated estimate of
// P(stage output correct) when `calibrated` is true; otherwise it is the
// stage's raw signal, not yet calibrated against labeled data.
export interface StageConfidenceDetail {
  score: number;
  raw: number;
  signal: string;
  method: string;
  calibrated: boolean;
  n: number | null;
  ci_low: number | null;
  ci_high: number | null;
  fallback: boolean;
}

export type PipelineConfidenceDetail = {
  [K in keyof PipelineConfidence]: StageConfidenceDetail | null;
};

export interface TurnComplete {
  dialogue_event: DialogueEvent;
  turn_count: number;
  expects_retry: boolean;
  message: string | null;
  pipeline_confidence: PipelineConfidence;
  // Optional so an older backend without D86 still renders.
  pipeline_confidence_detail?: PipelineConfidenceDetail;
  // Deterministically set by the backend (`dialogue/diagram_hint.py`), never
  // by the LLM — true only on an "explaining" turn whose classified
  // misconception is one of the curated, visually-clarifying ones. When
  // true, the frontend re-shows the SAME `given`-derived diagram the
  // problem header already shows (never new, answer-revealing content).
  diagram_hint: boolean;
  // `symmetry`-only, user-directed exception (see backend's
  // `dialogue/diagram_hint.py::should_reveal_symmetry_lines()`): the
  // correct `answer` field, present only once the student has missed this
  // exact step 2+ times in a row. When set, `SymmetryDiagram` draws the
  // actual line(s) of symmetry instead of the bare shape — every other
  // topic's `diagram_hint` never carries answer data, this is scoped
  // narrowly to symmetry alone.
  diagram_hint_reveal_answer: string | null;
}

export interface CreateSessionResponse {
  session_id: string;
  user_id: string;
}

// --- SSE event payloads (POST /sessions/{id}/steps) ------------------------
// Mirrors backend/src/studyhelp/api/routes/sessions.py's four event types.
// "verdict"/"classification" are structured diagnostic data, never gated —
// they are not generated prose. "message_chunk" is the ONLY event carrying
// LLM-generated child-facing text, and only ever arrives after the backend
// has already cleared the leakage filter and readability gate.

export interface VerdictEvent {
  event: "verdict";
  data: VerifyResult;
}

export interface ClassificationEvent {
  event: "classification";
  data: {
    source: "rule" | "llm" | "novel";
    misconception_id: string | null;
    bug_code: string | null;
    confidence: "high" | "low";
    rationale: string | null;
  };
}

export interface MessageChunkEvent {
  event: "message_chunk";
  data: { text: string };
}

export interface TurnCompleteEvent {
  event: "turn_complete";
  data: TurnComplete;
}

export interface ErrorEvent {
  event: "error";
  data: { detail: string };
}

export type SseEventPayload =
  | VerdictEvent
  | ClassificationEvent
  | MessageChunkEvent
  | TurnCompleteEvent
  | ErrorEvent;
