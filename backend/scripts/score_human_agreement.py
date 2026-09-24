"""Scores LLM-judge vs human agreement on the exported review subsets and
records it in the calibration artifact (ARCHITECTURE.md D86).

Fill the `human_*` columns of `eval_output/human_review/generate_rubric.csv`
(0/1 per rubric item) and the `human_grade` column of
`eval_output/human_review/rag_relevance.csv` (0/1/2), then run:

    python scripts/score_human_agreement.py

Reports Cohen's kappa (Cohen 1960) and raw percent agreement per rubric
item and for relevance (both on the 0/1/2 scale and binarised at grade 2),
then regenerates the report.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from report_calibration import ARTIFACT, REPORT, write_report
from studyhelp.calibration.metrics import cohen_kappa
from studyhelp.evaluation.judge import RUBRIC_ITEMS

REVIEW = Path(__file__).resolve().parents[1] / "eval_output" / "human_review"


def _agreement(judge: list[Any], human: list[Any]) -> dict[str, Any]:
    kappa = cohen_kappa(judge, human)
    agree = sum(1 for a, b in zip(judge, human, strict=True) if a == b)
    return {
        "n": len(judge),
        "percent_agreement": round(agree / len(judge), 4) if judge else None,
        "cohen_kappa": None if kappa is None else round(kappa, 4),
    }


def main() -> None:
    artifact = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    agreement: dict[str, Any] = dict(artifact.get("judge_agreement", {}))

    rubric_path = REVIEW / "generate_rubric.csv"
    if rubric_path.exists():
        rows = [
            r
            for r in csv.DictReader(rubric_path.open(encoding="utf-8"))
            if r[f"human_{RUBRIC_ITEMS[0]}"].strip()
        ]
        if rows:
            per_item = {
                item: _agreement(
                    [int(r[f"judge_{item}"]) for r in rows], [int(r[f"human_{item}"]) for r in rows]
                )
                for item in RUBRIC_ITEMS
            }
            overall = _agreement(
                [int(all(int(r[f"judge_{i}"]) for i in RUBRIC_ITEMS)) for r in rows],
                [int(all(int(r[f"human_{i}"]) for i in RUBRIC_ITEMS)) for r in rows],
            )
            agreement["generate_rubric"] = {"overall_pass": overall, "per_item": per_item}

    rel_path = REVIEW / "rag_relevance.csv"
    if rel_path.exists():
        rows = [
            r for r in csv.DictReader(rel_path.open(encoding="utf-8")) if r["human_grade"].strip()
        ]
        if rows:
            judge = [int(r["judge_grade"]) for r in rows]
            human = [int(r["human_grade"]) for r in rows]
            agreement["rag_relevance"] = {
                "graded_0_1_2": _agreement(judge, human),
                "binary_relevant_at_2": _agreement(
                    [int(g >= 2) for g in judge], [int(g >= 2) for g in human]
                ),
            }

    artifact["judge_agreement"] = agreement
    ARTIFACT.write_text(json.dumps(artifact, indent=1) + "\n", encoding="utf-8")
    write_report(artifact, REPORT)
    print(json.dumps(agreement, indent=1))


if __name__ == "__main__":
    main()
