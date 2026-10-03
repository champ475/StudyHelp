import { useCallback, useEffect, useMemo, useState } from "react";
import { createSession, fetchProblems } from "./api/client";
import { IdentityPicker } from "./components/IdentityPicker";
import { ProblemSolver } from "./components/ProblemSolver";
import type { ProblemSummary } from "./types";

interface Chapter {
  chapter: number;
  chapterTitle: string;
  isLegacy: boolean;
  problems: ProblemSummary[];
}

// `ncert_ref.chapter` is null for the 3 topics with no chapter in the
// current NCERT edition (ARCHITECTURE.md D82) — fall back to
// `ncert_ref_legacy` (the pre-D82 edition's chapter) so the picker still
// groups/labels these problems sensibly instead of collapsing them all
// into one `null` bucket.
function resolvedChapter(problem: ProblemSummary): { chapter: number; chapterTitle: string; isLegacy: boolean } {
  const { chapter, chapter_title } = problem.ncert_ref;
  if (chapter !== null && chapter_title !== null) {
    return { chapter, chapterTitle: chapter_title, isLegacy: false };
  }
  const legacy = problem.ncert_ref_legacy;
  if (legacy && legacy.chapter !== null && legacy.chapter_title !== null) {
    return { chapter: legacy.chapter, chapterTitle: legacy.chapter_title, isLegacy: true };
  }
  return { chapter: -1, chapterTitle: "Uncategorized", isLegacy: true };
}

function groupByChapter(problems: ProblemSummary[]): Chapter[] {
  const byChapter = new Map<number, Chapter>();
  for (const problem of problems) {
    const { chapter, chapterTitle, isLegacy } = resolvedChapter(problem);
    const existing = byChapter.get(chapter);
    if (existing) {
      existing.problems.push(problem);
    } else {
      byChapter.set(chapter, { chapter, chapterTitle, isLegacy, problems: [problem] });
    }
  }
  return Array.from(byChapter.values()).sort((a, b) => a.chapter - b.chapter);
}

export default function App() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isCreatingSession, setIsCreatingSession] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);

  const [problems, setProblems] = useState<ProblemSummary[] | null>(null);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [selectedClass, setSelectedClass] = useState<number | null>(null);
  const [selectedChapter, setSelectedChapter] = useState<number | null>(null);
  const [problemId, setProblemId] = useState<string | null>(null);
  const [studentGrade, setStudentGrade] = useState<number | null>(null);

  useEffect(() => {
    fetchProblems()
      .then(setProblems)
      .catch((error: unknown) =>
        setCatalogError(error instanceof Error ? error.message : String(error)),
      );
  }, []);

  // Class -> chapter -> problem (ARCHITECTURE.md D93). The catalog opens on
  // the student's own class when it has content, else the first class.
  const classes = useMemo(
    () => Array.from(new Set((problems ?? []).map((p) => p.ncert_ref.class))).sort((a, b) => a - b),
    [problems],
  );
  const chapters = useMemo(
    () => groupByChapter((problems ?? []).filter((p) => p.ncert_ref.class === selectedClass)),
    [problems, selectedClass],
  );
  const currentChapter = chapters.find((c) => c.chapter === selectedChapter);

  const selectClass = useCallback(
    (ncertClass: number) => {
      setSelectedClass(ncertClass);
      const firstChapter = groupByChapter(
        (problems ?? []).filter((p) => p.ncert_ref.class === ncertClass),
      )[0];
      setSelectedChapter(firstChapter?.chapter ?? null);
      setProblemId(firstChapter?.problems[0]?.problem_id ?? null);
    },
    [problems],
  );

  // Wait for the session: the catalog loads while the identity screen is
  // still up, and choosing a class before the student has said theirs
  // would always land on Class 5 (found in a live browser run, D96).
  useEffect(() => {
    if (!problems || !sessionId || selectedClass !== null || classes.length === 0) return;
    const preferred = studentGrade !== null && classes.includes(studentGrade) ? studentGrade : classes[0];
    if (preferred !== undefined) selectClass(preferred);
  }, [problems, sessionId, classes, studentGrade, selectedClass, selectClass]);

  const handleCreateSession = (displayName: string, grade?: number) => {
    setIsCreatingSession(true);
    setSessionError(null);
    if (grade !== undefined) setStudentGrade(grade);
    createSession(displayName, grade)
      .then((response) => setSessionId(response.session_id))
      .catch((error: unknown) => setSessionError(error instanceof Error ? error.message : String(error)))
      .finally(() => setIsCreatingSession(false));
  };

  return (
    <main className="app">
      <div className="app-topbar">
        <span className="app-brand">
          <span className="app-brand-mark" aria-hidden="true">
            📘
          </span>
          StudyHelp
        </span>
        <div className="app-topbar-badges">
          <span className="badge badge-dev" title="Local dev/tester build — not a real account or consent flow">
            🛠️ Dev / Tester Build
          </span>
        </div>
      </div>
      <div className="app-main">
        {!sessionId ? (
          <>
            <IdentityPicker onCreate={handleCreateSession} isCreating={isCreatingSession} />
            {sessionError && <p className="error-banner">{sessionError}</p>}
          </>
        ) : catalogError ? (
          <p className="error-banner">Could not load the problem catalog: {catalogError}</p>
        ) : !problems || !problemId ? (
          <p>Loading problems…</p>
        ) : (
          <>
            <div className="catalog-picker">
              <label>
                Class:
                <select
                  value={selectedClass ?? ""}
                  onChange={(event) => selectClass(Number(event.target.value))}
                >
                  {classes.map((ncertClass) => (
                    <option key={ncertClass} value={ncertClass}>
                      Class {ncertClass}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Chapter:
                <select
                  value={selectedChapter ?? ""}
                  onChange={(event) => {
                    const chapter = Number(event.target.value);
                    setSelectedChapter(chapter);
                    const first = chapters.find((c) => c.chapter === chapter)?.problems[0];
                    if (first) setProblemId(first.problem_id);
                  }}
                >
                  {chapters.map((chapter) => (
                    <option key={chapter.chapter} value={chapter.chapter}>
                      {chapter.isLegacy
                        ? `${chapter.chapterTitle} (older NCERT edition)`
                        : `${chapter.chapter}. ${chapter.chapterTitle}`}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Problem:
                <select value={problemId} onChange={(event) => setProblemId(event.target.value)}>
                  {currentChapter?.problems.map((problem) => (
                    <option key={problem.problem_id} value={problem.problem_id}>
                      {problem.display_label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <ProblemSolver key={problemId} sessionId={sessionId} problemId={problemId} />
          </>
        )}
      </div>
    </main>
  );
}
