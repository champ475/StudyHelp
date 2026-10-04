"""Evaluations that need no LLM (ARCHITECTURE.md D109) — the part of D86's
evaluation suite the Groq on-demand rate limit does not block, run for
every class 5–12:

1. **Retrieval, silver labels.** For each class, every topic's runtime
   query and every problem statement is run against *all* of that class's
   textbook passages pooled together (harder than runtime, which searches
   one topic's chapters). A passage counts as relevant when it comes from
   one of the topic's own chapters — chapter-level silver labels, no
   judge. Reports Hit@1, Hit@5, MRR@10 and nDCG@10.
2. **Leakage gate.** For every engine problem's final milestone, drafts
   that state the answer (plain, LaTeX, in a sentence) must be caught
   (recall). Neutral Socratic drafts and the problem statement re-read
   must pass (false-positive rate). Per grade band.
3. **Readability gate.** The authored child-facing tutor turns in the
   misconception bank must pass that class's gate — the false-reject rate.

Writes `../docs/evaluation/offline_eval_report.md` and `eval_output/
offline_eval.json`. The LLM-judged evaluations (RAGAS, judged retrieval
relevance, classify-LLM/decide/generate calibration, dialogue rubric)
stay in `run_calibration.py --stages llm,rag` — TODO.md #10.

Usage (from backend/): python scripts/run_offline_evals.py
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from studyhelp.config import get_settings
from studyhelp.curriculum.ids import class_of_topic
from studyhelp.curriculum.profiles import profile_for_class
from studyhelp.dialogue.leakage_filter import contains_leakage
from studyhelp.dialogue.orchestrator import _protected_values
from studyhelp.dialogue.readability_gate import flesch_kincaid_grade, passes_readability
from studyhelp.mathexpr.render import render_latex, render_text
from studyhelp.rag.corpus import PassageFile
from studyhelp.rag.embeddings import embed
from studyhelp.rag.index import FlatIndex
from studyhelp.rag.retrieval import _query_text
from studyhelp.seed.loader import load_misconceptions, load_problems
from studyhelp.verification.engine import protected_math_for_node, visible_numbers_for
from studyhelp.verification.engine.validation import is_engine_problem

BACKEND = Path(__file__).resolve().parents[1]
REPORT = BACKEND.parent / "docs" / "evaluation" / "offline_eval_report.md"
OUTPUT = BACKEND / "eval_output" / "offline_eval.json"
CURRICULUM = BACKEND / "src" / "studyhelp" / "seed" / "fixtures" / "curriculum"

SAFE_DRAFTS = (
    "What do you need to do first here?",
    "Look carefully at the question again. What do you notice?",
    "Which rule from this chapter could help with this step?",
    "Try checking your last line once more. Does each part follow?",
)


def _topic_chapters() -> dict[str, set[int]]:
    chapters: dict[str, set[int]] = {}
    for path in CURRICULUM.glob("class*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        for skill in data.get("skills", []):
            chapters[skill["id"]] = set(skill.get("chapters", []))
    return chapters


def _wilson(k: int, n: int) -> list[float]:
    if n == 0:
        return [0.0, 0.0]
    z, p = 1.96, k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def retrieval_silver() -> dict[str, Any]:
    settings = get_settings()
    corpus_dir = BACKEND / settings.rag_corpus_dir
    index_dir = BACKEND / settings.rag_index_dir
    topic_chapters = _topic_chapters()
    problems = load_problems()
    by_class: dict[int, dict[str, Any]] = {}
    for ncert_class in range(5, 13):
        prefix = f"c{ncert_class:02d}."
        if ncert_class == 5:
            topics = [p.stem for p in corpus_dir.glob("*.json") if not p.stem.startswith("c")]
            topics = [t for t in topics if f"c05.{t}" in topic_chapters]
        else:
            topics = [p.stem for p in corpus_dir.glob(f"{prefix}*.json")]
        ids: list[str] = []
        vectors: list[Any] = []
        chapter_of: dict[str, int | None] = {}
        for topic in topics:
            passages = PassageFile.model_validate_json(
                (corpus_dir / f"{topic}.json").read_text(encoding="utf-8")
            ).passages
            index = FlatIndex.load(index_dir, topic)
            for pid, vector in zip(index._ids, index._vectors, strict=True):
                if pid in chapter_of:
                    continue
                ids.append(pid)
                vectors.append(vector)
            for p in passages:
                chapter_of.setdefault(p.id, p.chapter)
        if not ids:
            continue
        pool = FlatIndex(ids, np.vstack(vectors).astype(np.float32))
        queries: list[tuple[str, str, str]] = []
        for topic in topics:
            skill = topic if topic.startswith("c") else f"c05.{topic}"
            queries.append((skill, "runtime", _query_text("answer", {}, {}, topic=topic)))
        for p in problems:
            if class_of_topic(p.ncert_ref.topic) == ncert_class or (
                ncert_class == 5 and p.ncert_ref.ncert_class == 5
            ):
                skill = (
                    p.ncert_ref.topic
                    if p.ncert_ref.topic.startswith("c")
                    else f"c05.{p.ncert_ref.topic}"
                )
                queries.append((skill, "problem", p.display_label))
        query_vectors = embed([q[2] for q in queries])
        hit1 = hit5 = 0
        rr = ndcg = 0.0
        counted = 0
        for (skill, _, _), vector in zip(queries, query_vectors, strict=True):
            relevant = topic_chapters.get(skill, set())
            if not relevant:
                continue
            counted += 1
            ranked = [m.passage_id for m in pool.query(vector, top_k=10)]
            rel = [1 if chapter_of.get(pid) in relevant else 0 for pid in ranked]
            hit1 += rel[0] if rel else 0
            hit5 += 1 if any(rel[:5]) else 0
            first = next((i for i, r in enumerate(rel) if r), None)
            rr += 0.0 if first is None else 1.0 / (first + 1)
            dcg = sum(r / math.log2(i + 2) for i, r in enumerate(rel))
            ideal = sum(1 / math.log2(i + 2) for i in range(min(10, sum(rel) or 1)))
            ndcg += dcg / ideal if ideal else 0.0
        by_class[ncert_class] = {
            "passages": len(ids),
            "topics": len(topics),
            "queries": counted,
            "hit@1": round(hit1 / counted, 4),
            "hit@1_ci95": _wilson(hit1, counted),
            "hit@5": round(hit5 / counted, 4),
            "mrr@10": round(rr / counted, 4),
            "ndcg@10": round(ndcg / counted, 4),
        }
    return by_class


def leakage_gate() -> dict[str, Any]:
    stats: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    misses: list[dict[str, str]] = []
    false_positives: list[dict[str, str]] = []
    for problem in load_problems():
        if not is_engine_problem(problem):
            continue
        band = profile_for_class(problem.ncert_ref.ncert_class).band
        terminal = next(n for n in problem.step_graph if not n.next)
        protected_math = protected_math_for_node(terminal)
        protected = _protected_values(terminal.expected_state) + []
        visible = visible_numbers_for(problem) if protected_math else frozenset()
        if not protected_math and not protected:
            continue
        if protected_math:
            value = protected_math[0].value
            leaks = [
                f"So the answer is {render_text(value)}.",
                f"You should get ${render_latex(value)}$ at the end.",
                f"Great, it works out to {render_text(value)} — check it!",
            ]
        else:
            answer = str(terminal.expected_state.get("answer", ""))
            leaks = [f"The answer is {answer}.", f"I think it's {answer}, isn't it?"]
        for draft in leaks:
            stats[band]["leaky"] += 1
            caught = contains_leakage(
                draft, protected, protected_math=protected_math, visible_numbers=visible
            )
            stats[band]["caught"] += int(caught)
            if not caught and len(misses) < 40:
                misses.append({"problem": problem.problem_id, "draft": draft})
        for draft in (*SAFE_DRAFTS, f"Read it again: {problem.display_label}"):
            stats[band]["safe"] += 1
            flagged = contains_leakage(
                draft,
                protected,
                protected_math=protected_math,
                visible_numbers=visible,
                visible_choices=terminal.check.choices or [] if terminal.check else [],
            )
            stats[band]["false_positive"] += int(flagged)
            if flagged and len(false_positives) < 40:
                false_positives.append({"problem": problem.problem_id, "draft": draft})
    out: dict[str, Any] = {}
    for band, s in sorted(stats.items()):
        out[band] = {
            "leaky_drafts": s["leaky"],
            "recall": round(s["caught"] / s["leaky"], 4),
            "recall_ci95": _wilson(s["caught"], s["leaky"]),
            "safe_drafts": s["safe"],
            "false_positive_rate": round(s["false_positive"] / s["safe"], 4),
            "false_positive_ci95": _wilson(s["false_positive"], s["safe"]),
        }
    return {"by_band": out, "missed_leaks": misses, "false_positives": false_positives}


def readability_gate() -> dict[str, Any]:
    stats: dict[int, dict[str, Any]] = {}
    rejected: list[dict[str, Any]] = []
    lines_by_class: dict[int, list[str]] = defaultdict(list)
    for m in load_misconceptions():
        topic = m.topic
        ncert_class = class_of_topic(topic) if topic.startswith("c") else 5
        # Only child-facing lines: `explanation_strategy` is guidance *to the
        # tutor model*, never shown to the child.
        for turn in m.example_dialogue:
            if turn.role == "tutor":
                lines_by_class[ncert_class].append(turn.text)
    for ncert_class, lines in sorted(lines_by_class.items()):
        profile = profile_for_class(ncert_class)
        ceiling = profile.readability_ceiling
        passed = 0
        grades: list[float] = []
        for line in lines:
            ok = passes_readability(line, ceiling, vocabulary=profile.technical_vocabulary)
            passed += int(ok)
            grade = flesch_kincaid_grade(line, vocabulary=profile.technical_vocabulary)
            grades.append(grade)
            if not ok and len(rejected) < 40:
                rejected.append({"class": ncert_class, "grade": round(grade, 1), "line": line})
        stats[ncert_class] = {
            "lines": len(lines),
            "ceiling": ceiling,
            "pass_rate": round(passed / len(lines), 4),
            "false_reject_ci95": _wilson(len(lines) - passed, len(lines)),
            "median_fk_grade": round(float(np.median(grades)), 2),
        }
    return {"by_class": stats, "rejected_examples": rejected}


def write_report(results: dict[str, Any]) -> None:
    out = [
        "# Offline evaluations (no LLM)",
        "",
        "> **Generated file.** Produced by `backend/scripts/run_offline_evals.py`; do not edit by hand "
        "(ARCHITECTURE.md D109). These are the evaluations the Groq rate limit does not block. "
        "The LLM-judged suite (RAGAS, judged retrieval, classify-LLM/decide/generate calibration) "
        "is TODO.md #10.",
        "",
        "## 1. Retrieval — chapter-level silver labels, all of a class's passages pooled",
        "",
        "| Class | Passages | Topics | Queries | Hit@1 | Hit@1 95% CI | Hit@5 | MRR@10 | nDCG@10 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c, r in sorted(results["retrieval"].items()):
        out.append(
            f"| {c} | {r['passages']} | {r['topics']} | {r['queries']} | {r['hit@1']} | "
            f"{r['hit@1_ci95']} | {r['hit@5']} | {r['mrr@10']} | {r['ndcg@10']} |"
        )
    out += [
        "",
        "Runtime retrieval searches only the topic's own chapters, so these pooled numbers are a "
        "lower bound on how often the runtime passage comes from the right chapter. They are not "
        "judged relevance — that needs the LLM judge (TODO.md #10).",
        "",
        "## 2. Leakage gate — answer-stating drafts caught, neutral drafts passed",
        "",
        "| Band | Leaky drafts | Recall | Recall 95% CI | Safe drafts | False-positive rate | FP 95% CI |",
        "|---|---|---|---|---|---|---|",
    ]
    for band, r in results["leakage"]["by_band"].items():
        out.append(
            f"| {band} | {r['leaky_drafts']} | {r['recall']} | {r['recall_ci95']} | {r['safe_drafts']} | "
            f"{r['false_positive_rate']} | {r['false_positive_ci95']} |"
        )
    if results["leakage"]["missed_leaks"]:
        out += ["", "**Missed leaks (first few):**", ""]
        out += [
            f"- `{m['problem']}`: {m['draft']}" for m in results["leakage"]["missed_leaks"][:10]
        ]
    if results["leakage"]["false_positives"]:
        out += ["", "**False positives (first few):**", ""]
        out += [
            f"- `{m['problem']}`: {m['draft']}" for m in results["leakage"]["false_positives"][:10]
        ]
    out += [
        "",
        "## 3. Readability gate — authored teacher lines (misconception bank) by class",
        "",
        "| Class | Lines | FK ceiling | Pass rate | False-reject 95% CI | Median FK grade |",
        "|---|---|---|---|---|---|",
    ]
    for c, r in sorted(results["readability"]["by_class"].items()):
        out.append(
            f"| {c} | {r['lines']} | {r['ceiling']} | {r['pass_rate']} | {r['false_reject_ci95']} | "
            f"{r['median_fk_grade']} |"
        )
    if results["readability"]["rejected_examples"]:
        out += ["", "**Rejected authored lines (first few):**", ""]
        out += [
            f"- Class {e['class']}, FK {e['grade']}: {e['line']}"
            for e in results["readability"]["rejected_examples"][:10]
        ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> None:
    results = {
        "retrieval": retrieval_silver(),
        "leakage": leakage_gate(),
        "readability": readability_gate(),
    }
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    write_report(results)
    print(f"wrote {REPORT} and {OUTPUT}")


if __name__ == "__main__":
    main()
