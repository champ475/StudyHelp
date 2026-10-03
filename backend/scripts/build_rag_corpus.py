"""Build `rag_corpus/<topic>.json` passage files for every class that has a
manifest (`src/studyhelp/seed/fixtures/rag_manifests/class<NN>.json`) —
ARCHITECTURE.md D83, generalised to Classes 5–12 by D94. Idempotent; every
output is a gitignored build artifact, never committed (D83).

Source layout (gitignored, never committed — D83):
  backend/data/ncert_raw/textbook/<manifest.textbook_subdir>/<chapter file>.pdf
      Class 5 keeps its original flat layout (subdir ""); Classes 6–12 use
      class06/, class07/, ...
  backend/data/ncert_raw/solution_bank/<topic>.json   (optional)
      list of {"citation": str, "text": str, "chapter"?: int}

Chapters whose extracted text looks math-garbled (`rag/build.py::
garble_ratio`) are skipped and listed in the report, never embedded —
choose a math-aware extractor with --extractor once one is installed.

Run from `backend/`:  python scripts/build_rag_corpus.py [--class 7] [--extractor pypdf]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from studyhelp.rag.build import (
    EXTRACTORS,
    GARBLE_THRESHOLD,
    ChapterReport,
    build_solution_bank_passages,
    build_textbook_passages,
    load_manifests,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEXTBOOK_ROOT = BACKEND_ROOT / "data" / "ncert_raw" / "textbook"
SOLUTION_BANK_DIR = BACKEND_ROOT / "data" / "ncert_raw" / "solution_bank"
CORPUS_DIR = BACKEND_ROOT / "src" / "studyhelp" / "seed" / "fixtures" / "rag_corpus"
MANIFEST_DIR = BACKEND_ROOT / "src" / "studyhelp" / "seed" / "fixtures" / "rag_manifests"
REPORT_PATH = BACKEND_ROOT / "eval_output" / "rag_build_report.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--class", dest="ncert_class", type=int, default=None)
    parser.add_argument("--extractor", choices=sorted(EXTRACTORS), default="pypdf")
    parser.add_argument("--garble-threshold", type=float, default=GARBLE_THRESHOLD)
    args = parser.parse_args()

    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    reports: list[ChapterReport] = []
    for manifest in load_manifests(MANIFEST_DIR):
        if args.ncert_class is not None and manifest.ncert_class != args.ncert_class:
            continue
        for topic in manifest.topics:
            passages = build_textbook_passages(
                manifest,
                topic,
                TEXTBOOK_ROOT,
                extractor=EXTRACTORS[args.extractor],
                garble_threshold=args.garble_threshold,
                reports=reports,
            )
            passages.extend(
                build_solution_bank_passages(
                    topic, SOLUTION_BANK_DIR, ncert_class=manifest.ncert_class
                )
            )
            out_path = CORPUS_DIR / f"{topic}.json"
            out_path.write_text(
                json.dumps({"topic": topic, "passages": passages}, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            print(f"{topic}: {len(passages)} passages -> {out_path.relative_to(BACKEND_ROOT)}")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        json.dumps([r.model_dump() for r in reports], indent=2), encoding="utf-8"
    )
    for status in ("missing", "garbled"):
        bad = [r for r in reports if r.status == status]
        if bad:
            print(f"\n{len(bad)} chapter(s) {status}:")
            for r in bad:
                print(
                    f"  class {r.ncert_class} ch{r.chapter:02d} {r.file} (garble={r.garble_ratio})"
                )
    print(f"\nReport: {REPORT_PATH.relative_to(BACKEND_ROOT)}")


if __name__ == "__main__":
    main()
