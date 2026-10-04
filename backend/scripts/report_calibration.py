"""Renders `docs/evaluation/confidence_report.md` from the calibration artifact.

Generated, never hand-edited: every number in it comes from
`seed/fixtures/calibration/calibration.json`, which `run_calibration.py`
wrote. Re-run either script to regenerate.

Usage (from backend/): python scripts/report_calibration.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[1]
ARTIFACT = BACKEND / "src" / "studyhelp" / "seed" / "fixtures" / "calibration" / "calibration.json"
REPORT = BACKEND.parent / "docs" / "evaluation" / "confidence_report.md"

STAGE_TITLES = {
    "verify": "Verify (deterministic verifier)",
    "classify_rule": "Classify — buggy-rule matcher",
    "verify_engine": "Verify — Classes 6–12 engine (by grade band)",
    "classify_malrule": "Classify — Classes 6–12 malrules and proof errors",
    "classify_llm": "Classify — closed-set LLM fallback",
    "textbook_lookup": "Textbook lookup (RAG retrieval)",
    "decide": "Decide",
    "generate": "Generate",
}


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.4f}"
    if isinstance(value, list) and len(value) == 2:
        return f"[{_fmt(value[0])}, {_fmt(value[1])}]"
    return str(value)


def _comparison_table(evaluation: dict[str, dict[str, Any]]) -> list[str]:
    lines = [
        "| Score | n | Accuracy | Mean conf. | ECE ↓ | MCE ↓ | Brier ↓ | AUROC ↑ |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, m in evaluation.items():
        lines.append(
            f"| {name} | {m.get('n')} | {_fmt(m.get('accuracy'))} | {_fmt(m.get('mean_confidence'))} "
            f"| {_fmt(m.get('ece'))} | {_fmt(m.get('mce'))} | {_fmt(m.get('brier'))} | {_fmt(m.get('auroc'))} |"
        )
    return lines


def _binned_table(calibrator: dict[str, Any]) -> list[str]:
    lines = [
        "| Raw signal (key) | Correct / n | Calibrated P(correct) | 95% CI (Wilson) |",
        "|---|---|---|---|",
    ]
    for key, b in calibrator["bins"].items():
        lines.append(
            f"| `{key}` | {b['successes']} / {b['n']} | {_fmt(b['posterior_mean'])} | {_fmt(b['ci95'])} |"
        )
    return lines


def write_report(artifact: dict[str, Any], path: Path) -> None:
    out: list[str] = [
        "# Pipeline confidence — calibration & evaluation report",
        "",
        "> **Generated file.** Produced by `backend/scripts/run_calibration.py` from "
        "`backend/src/studyhelp/seed/fixtures/calibration/calibration.json`; do not edit by hand. "
        "Method and citations: [`docs/confidence_methodology.md`](../confidence_methodology.md) "
        "(ARCHITECTURE.md D86).",
        "",
        f"- Generated: `{artifact.get('generated_at')}` at commit `{artifact.get('git_commit')}`, "
        f"seed {artifact.get('seed')}, {artifact.get('folds')}-fold cross-fitting for every calibrated-score metric.",
        f"- Models: tutor `{artifact['models'].get('tutor')}`, judge `{artifact['models'].get('judge')}`, "
        f"embedding `{artifact['models'].get('embedding')}`.",
        "- **Definition used for every stage:** confidence = calibrated estimate of P(stage output is correct), "
        "fitted on a labeled evaluation set. `legacy_d84` = the hand-set value D84 logged; "
        "`raw_d86` = the measured raw signal; `calibrated_oof` = calibrated score, out-of-fold.",
        "",
    ]
    stages = artifact.get("stages", {})
    for stage, title in STAGE_TITLES.items():
        entry = stages.get(stage)
        out.append(f"## {title}")
        out.append("")
        if not entry:
            out += [
                "_Not yet calibrated — the runtime reports this stage's raw signal with `calibrated=false`._",
                "",
            ]
            continue
        out.append(f"- **Raw signal:** {entry.get('raw_signal')}")
        out.append(f"- **Label (ground truth):** {entry.get('label')}")
        if entry.get("judge_model"):
            out.append(f"- **Judge:** `{entry['judge_model']}`")
        out.append(f"- **Dataset:** `{json.dumps(entry.get('dataset'))}`")
        out.append("")
        for key in (
            "evaluation",
            "evaluation_top1",
            "evaluation_all_pairs",
            "evaluation_on_fired_cases_unweighted_mix",
        ):
            if key in entry:
                out.append(f"**{key.replace('_', ' ')}**")
                out.append("")
                out += _comparison_table(entry[key])
                out.append("")
        cal = entry["calibrator"]
        if cal["type"] == "binned":
            out.append("**Calibration table (fitted on all examples; shipped at runtime)**")
            out.append("")
            out += _binned_table(cal)
            out.append("")
        elif cal["type"] == "isotonic":
            out.append("**Isotonic blocks (cosine → P(relevant))**")
            out.append("")
            out.append("| Cosine range | Relevant / n | P(relevant) |")
            out.append("|---|---|---|")
            for b in cal["blocks"]:
                out.append(
                    f"| {b['x_min']:.3f} – {b['x_max']:.3f} | {b['successes']} / {b['n']} | {_fmt(b['posterior_mean'])} |"
                )
            out.append("")
        elif cal["type"] == "platt":
            out.append(
                f"**Platt model:** features `{cal['feature_names']}`, weights `{cal['weights']}`, "
                f"bias `{cal['bias']}`, n={cal['n']}, L2={cal['l2']}"
            )
            out.append("")
        if stage in ("classify_rule", "classify_malrule"):
            out.append(
                f"**Per-rule posterior** (prior P(bug)={entry.get('prior')} vs a random slip; "
                "0.25 / 0.75 shown as sensitivity analysis)"
            )
            out.append("")
            out.append(
                "| Rule | TP | FN | FP | TN | Sensitivity | False-fire rate | P(correct) | 95% CI | @0.25 | @0.75 | False fires from |"
            )
            out.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
            for r in entry["per_rule"]:
                out.append(
                    f"| {r['bug_code']} | {r['tp']} | {r['fn']} | {r['fp']} | {r['tn']} | {_fmt(r['sensitivity'])} "
                    f"| {_fmt(r['false_fire_rate'])} | {_fmt(r['posterior_prior_0.5'])} | {_fmt(r['ci95'])} "
                    f"| {_fmt(r['posterior_prior_0.25'])} | {_fmt(r['posterior_prior_0.75'])} "
                    f"| {', '.join(f'{k}×{v}' for k, v in r['false_fires_by_origin'].items()) or '—'} |"
                )
            out.append("")
        for key in (
            "accuracy_by_origin",
            "error_type_by_origin",
            "rubric_item_pass_rates",
            "attempts_distribution",
        ):
            if key in entry:
                out.append(f"**{key.replace('_', ' ')}:** `{json.dumps(entry[key])}`")
                out.append("")
        if entry.get("verdict_errors_outside_passthrough"):
            out.append("**Verdict errors outside the passthrough tier (flagged for review):**")
            out.append("")
            for e in entry["verdict_errors_outside_passthrough"]:
                out.append(
                    f"- `{e['problem_id']}` after `{e.get('accepted', [])}`: "
                    f"`{e.get('text', json.dumps(e.get('fields'), ensure_ascii=False))}` "
                    f"({e['origin']}, {e['tier']}, truth_valid={e['truth_valid']})"
                )
            out.append("")
        if entry.get("pending"):
            out.append(f"_Pending:_ {entry['pending']}")
            out.append("")

    rag = artifact.get("rag") or {}
    out.append("## RAG evaluation")
    out.append("")
    if not rag:
        out += ["_Not yet run._", ""]
    else:
        th = rag.get("threshold", {})
        out.append(
            f"- **Data-derived acceptance threshold:** {_fmt(th.get('value'))} "
            f"(target precision {th.get('target_precision')}; rule: {th.get('rule')}); "
            f"top-1 coverage at threshold {_fmt(th.get('top1_coverage_at_threshold'))}, "
            f"top-1 precision at threshold `{json.dumps(th.get('top1_precision_at_threshold'))}`. "
            f"Fallback when null: {th.get('fallback_if_null')}."
        )
        out.append("")
        ir = rag.get("retrieval_ir_metrics", {})
        if ir:
            out.append("**Retrieval (BEIR-style, judged pool)**")
            out.append("")
            out.append("| Metric | Value |")
            out.append("|---|---|")
            for k, v in ir.items():
                if k in ("per_topic", "grade_distribution"):
                    continue
                out.append(f"| {k} | {_fmt(v)} |")
            out.append("")
            out.append(
                f"Grade distribution: `{json.dumps(ir.get('grade_distribution'))}`; per topic P@1: `{json.dumps(ir.get('per_topic'))}`"
            )
            out.append("")
        ragas = rag.get("ragas")
        if ragas:
            out.append(
                f"**RAGAS** (`ragas` {ragas.get('ragas_version')}, judge `{ragas.get('judge_model')}`, "
                f"embeddings `{ragas.get('embedding_model')}`, {ragas.get('evaluated_turns')} grounded turns)"
            )
            out.append("")
            out.append("| Metric | Mean | SD | n |")
            out.append("|---|---|---|---|")
            for name, m in ragas["metrics"].items():
                out.append(
                    f"| {name} | {_fmt(m.get('mean'))} | {_fmt(m.get('std'))} | {m.get('n')} |"
                )
            out.append("")
    agreement = artifact.get("judge_agreement") or {}
    out.append("## Judge–human agreement")
    out.append("")
    if not agreement:
        out.append(
            "_Pending human ratings._ Fill `backend/eval_output/human_review/*.csv` and run "
            "`python scripts/score_human_agreement.py`. Until then, every judge-labelled number above "
            "(generate rubric, RAG relevance, RAGAS) should be reported as LLM-judge-based."
        )
    else:
        for name, a in agreement.items():
            out.append(f"- **{name}:** `{json.dumps(a)}`")
    out.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    write_report(json.loads(ARTIFACT.read_text(encoding="utf-8")), REPORT)
    print(f"wrote {REPORT}")
