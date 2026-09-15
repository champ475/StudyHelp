import { useEffect, useMemo, useState } from "react";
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
  const [selectedChapter, setSelectedChapter] = useState<number | null>(null);
  const [problemId, setProblemId] = useState<string | null>(null);

  useEffect(() => {
    fetchProblems()
      .then((loaded) => {
        setProblems(loaded);
        const first = loaded[0];
        if (first) {
          setSelectedChapter(resolvedChapter(first).chapter);
          setProblemId(first.problem_id);
        }
      })
      .catch((error: unknown) =>
        setCatalogError(error instanceof Error ? error.message : String(error)),
      );
  }, []);

  const chapters = useMemo(() => groupByChapter(problems ?? []), [problems]);
  const currentChapter = chapters.find((c) => c.chapter === selectedChapter);

  const handleCreateSession = (displayName: string) => {
    setIsCreatingSession(true);
    setSessionError(null);
    createSession(displayName)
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
