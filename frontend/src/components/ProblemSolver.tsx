import { useCallback, useEffect, useMemo, useState } from "react";
import { fetchProblem, submitStep } from "../api/client";
import { computeFrontier } from "../frontier";
import { latexToMathJson } from "../math/mathjson";
import {
  isUnconfirmedLine,
  isValidIntermediate,
  type PublicProblem,
  type StudentStep,
  type VerifyResult,
} from "../types";
import type { ChatMessage } from "./ChatPanel";
import { DiagramPanel } from "./DiagramPanel";
import { FreeTextStepper, type LineMode } from "./FreeTextStepper";

interface ProblemSolverProps {
  sessionId: string;
  problemId: string;
}

let messageIdCounter = 0;
function nextMessageId(): string {
  messageIdCounter += 1;
  return `msg-${messageIdCounter}`;
}

export function ProblemSolver({ sessionId, problemId }: ProblemSolverProps) {
  const [problem, setProblem] = useState<PublicProblem | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [acceptedStepIds, setAcceptedStepIds] = useState<string[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [lastVerdict, setLastVerdict] = useState<VerifyResult | null>(null);
  const [solved, setSolved] = useState(false);
  const [lockedTexts, setLockedTexts] = useState<string[]>([]);
  const [lockedModes, setLockedModes] = useState<LineMode[]>([]);
  const [activeText, setActiveText] = useState("");
  // Structured proofs (D102): the reason picked for the active line, and
  // the reason shown beside each locked line.
  const [activeReason, setActiveReason] = useState("");
  const [lockedReasons, setLockedReasons] = useState<(string | null)[]>([]);
  // Engine problems (Classes 6-12, ARCHITECTURE.md D91): the fields of the
  // student's last locked math line, sent so the backend can accept an
  // unauthored line that's a valid transform of it.
  const [previousLine, setPreviousLine] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchProblem(problemId)
      .then((loaded) => {
        if (!cancelled) setProblem(loaded);
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(error instanceof Error ? error.message : String(error));
      });
    return () => {
      cancelled = true;
    };
  }, [problemId]);

  const lockLine = useCallback((text: string, mode: LineMode, fields: Record<string, unknown>) => {
    setLockedTexts((prev) => [...prev, text]);
    setLockedModes((prev) => [...prev, mode]);
    setLockedReasons((prev) => [...prev, typeof fields.reason === "string" ? fields.reason : null]);
    setActiveText("");
    setActiveReason("");
    if (mode === "math") setPreviousLine(fields);
  }, []);

  const handleSubmit = useCallback(
    async (step: StudentStep, text: string, mode: LineMode) => {
      setIsSubmitting(true);
      setLastVerdict(null);
      let streamingMessageId: string | null = null;
      let accumulatedText = "";
      // This attempt's own verdict — never the `lastVerdict` state, which
      // inside this callback is still the PREVIOUS attempt's (a stale
      // closure the escalation branch below used to read).
      let verdictForThisAttempt: VerifyResult | null = null;
      let locked = false;
      // Messages render directly under the line attempt they respond to
      // (CLAUDE.md Bug4). Keyed by locked-line count rather than accepted-
      // step count: on engine problems an unauthored-but-valid line locks
      // without advancing the problem.
      const stepIndexForThisAttempt = lockedTexts.length;

      try {
        for await (const event of submitStep(sessionId, {
          problem_id: problemId,
          accepted_step_ids: acceptedStepIds,
          student_step: step,
          previous_line: mode === "math" ? previousLine : null,
        })) {
          if (event.event === "verdict") {
            verdictForThisAttempt = event.data;
            setLastVerdict(event.data);
            if (event.data.is_valid && event.data.matched_step_id) {
              const matchedId = event.data.matched_step_id;
              setAcceptedStepIds((prev) => (prev.includes(matchedId) ? prev : [...prev, matchedId]));
              lockLine(text, mode, step.fields as Record<string, unknown>);
              locked = true;
            } else if (isValidIntermediate(event.data) || isUnconfirmedLine(event.data)) {
              lockLine(text, mode, step.fields as Record<string, unknown>);
              locked = true;
            }
          } else if (event.event === "message_chunk") {
            accumulatedText = accumulatedText ? `${accumulatedText} ${event.data.text}` : event.data.text;
            if (streamingMessageId === null) {
              streamingMessageId = nextMessageId();
              const id = streamingMessageId;
              setMessages((prev) => [
                ...prev,
                { id, text: accumulatedText, stepIndex: stepIndexForThisAttempt },
              ]);
            } else {
              const id = streamingMessageId;
              const textSoFar = accumulatedText;
              setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, text: textSoFar } : m)));
            }
          } else if (event.event === "turn_complete") {
            const nearest = verdictForThisAttempt?.error_signal?.nearest_matched_step_id;
            if (event.data.dialogue_event === "escalated" && nearest) {
              // Turn budget spent: the worked example is shown and the
              // student moves on (D14) — the step counts as done.
              setAcceptedStepIds((prev) => (prev.includes(nearest) ? prev : [...prev, nearest]));
              if (!locked) lockLine(text, mode, step.fields as Record<string, unknown>);
            }
            // A "resolved" message is the one-off post-correct reflection
            // (backend's `_generate_concept_check_message`) — rendered
            // visibly differently, never as a question needing a reply
            // (open-ended-review Issue C).
            if (event.data.dialogue_event === "resolved" && streamingMessageId !== null) {
              const id = streamingMessageId;
              setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, isReflection: true } : m)));
            }
            // Dev/tester confidence display (ARCHITECTURE.md D85).
            if (streamingMessageId !== null) {
              const id = streamingMessageId;
              const confidence = event.data.pipeline_confidence;
              const confidenceDetail = event.data.pipeline_confidence_detail;
              setMessages((prev) =>
                prev.map((m) => (m.id === id ? { ...m, confidence, confidenceDetail } : m)),
              );
            }
            // Deterministic per the backend (`dialogue/diagram_hint.py`).
            if (event.data.diagram_hint && streamingMessageId !== null) {
              const id = streamingMessageId;
              const revealAnswer = event.data.diagram_hint_reveal_answer;
              setMessages((prev) =>
                prev.map((m) => (m.id === id ? { ...m, showDiagram: true, revealAnswer } : m)),
              );
            }
          } else if (event.event === "error") {
            setLoadError(event.data.detail);
          }
        }
      } finally {
        setIsSubmitting(false);
      }
    },
    [sessionId, problemId, acceptedStepIds, lockedTexts.length, previousLine, lockLine],
  );

  useEffect(() => {
    if (!problem) return;
    // Terminal means "no further DAG steps" (`next.length === 0`) — mirrors
    // the backend's `problem_is_complete` check, never a type-name check.
    const terminalReached = acceptedStepIds.some((id) => {
      const node = problem.step_graph.find((n) => n.step_id === id);
      return node && node.next.length === 0;
    });
    setSolved(terminalReached);
  }, [problem, acceptedStepIds]);

  const frontier = useMemo(
    () => (problem ? computeFrontier(problem, acceptedStepIds) : []),
    [problem, acceptedStepIds],
  );
  // Which input to offer is UI convenience only — the backend verifies
  // against every reachable node regardless (D1, D91).
  const activeMode: LineMode = frontier.some((node) => node.input_mode === "proof")
    ? "proof"
    : frontier.some((node) => node.input_mode === "math")
      ? "math"
      : "text";
  const reasons = Array.isArray(problem?.given.reasons)
    ? (problem.given.reasons as unknown[]).filter((r): r is string => typeof r === "string")
    : null;
  const facts = Array.isArray(problem?.given.facts)
    ? (problem.given.facts as unknown[]).filter((f): f is string => typeof f === "string")
    : [];
  const activeChoices = frontier.find((node) => node.choices && node.choices.length > 0)?.choices ?? null;

  const handleCommit = useCallback(() => {
    if (!activeText.trim()) return;
    const text = activeText;
    if (activeMode === "proof") {
      if (!activeReason) return;
      const reason = activeReason;
      void latexToMathJson(text).then((mathjson) =>
        handleSubmit({ step_type: "proof_line", fields: { mathjson, latex: text, reason } }, text, "proof"),
      );
    } else if (activeMode === "math") {
      void latexToMathJson(text).then((mathjson) =>
        handleSubmit({ step_type: "math_line", fields: { mathjson, latex: text } }, text, "math"),
      );
    } else {
      void handleSubmit({ step_type: "free_text_step", fields: { text } }, text, "text");
    }
  }, [activeText, activeMode, activeReason, handleSubmit]);

  // Every hook must run on every render regardless of the early returns
  // below (Rules of Hooks).
  const messagesByStepIndex = useMemo(() => {
    const grouped: ChatMessage[][] = [];
    for (const message of messages) {
      (grouped[message.stepIndex] ??= []).push(message);
    }
    return grouped;
  }, [messages]);

  if (loadError) {
    return <p className="error-banner">Could not load problem: {loadError}</p>;
  }
  if (!problem) {
    return <p>Loading problem…</p>;
  }

  const frontierHint = frontier[0]?.hint;
  const totalSteps = problem.step_graph.length || 1;
  const progressPercent = Math.min(100, Math.round((acceptedStepIds.length / totalSteps) * 100));

  return (
    <div className="problem-solver">
      <h2>{problem.display_label}</h2>
      {facts.length > 0 && (
        <div className="proof-given">
          <span className="proof-given-label">Given:</span>
          <ul>
            {facts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
        </div>
      )}
      <DiagramPanel problem={problem} />
      <div className="progress-track">
        <div
          className="progress-bar"
          role="progressbar"
          aria-valuenow={acceptedStepIds.length}
          aria-valuemin={0}
          aria-valuemax={totalSteps}
          aria-label="Problem progress"
        >
          <div className="progress-bar-fill" style={{ width: `${progressPercent}%` }} />
        </div>
        <p className="progress-note">Steps completed: {acceptedStepIds.length}</p>
      </div>

      {lastVerdict && !lastVerdict.is_valid && (
        <p className="verdict-banner incorrect" role="alert">
          Not quite — let&apos;s look at it together.
        </p>
      )}
      {lastVerdict && isValidIntermediate(lastVerdict) && (
        <p className="verdict-banner intermediate" role="status">
          That line is correct — keep going.
        </p>
      )}
      {lastVerdict && isUnconfirmedLine(lastVerdict) && (
        <p className="verdict-banner intermediate" role="status">
          Noted — keep going towards what you need to prove.
        </p>
      )}

      <FreeTextStepper
        lockedTexts={lockedTexts}
        lockedModes={lockedModes}
        activeText={activeText}
        onActiveTextChange={setActiveText}
        onCommit={handleCommit}
        disabled={isSubmitting}
        solved={solved}
        hint={frontierHint}
        messagesByStepIndex={messagesByStepIndex}
        isThinking={isSubmitting}
        problem={problem}
        inputMode={activeMode}
        choices={activeChoices}
        reasons={reasons}
        activeReason={activeReason}
        onReasonChange={setActiveReason}
        lockedReasons={lockedReasons}
      />

      {solved && <p className="solved-banner">Solved! Great work.</p>}
    </div>
  );
}
