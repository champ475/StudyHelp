"""Expand content templates into committed problem fixtures (ARCHITECTURE.md
D95). Deterministic: re-running with unchanged templates rewrites
byte-identical files, so `git diff` shows exactly what a template change
did. Every problem is CAS-validated (`validate_engine_problem`) before it
is written; a failing template writes nothing.

Templates: src/studyhelp/seed/fixtures/content_templates/class<NN>/*.json
Output:    src/studyhelp/seed/fixtures/problems/<topic>/<problem_id>.json

Run from `backend/`:  python scripts/generate_problems.py [--class 7] [--check]
  --check   don't write; exit 1 if any committed fixture is stale.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from studyhelp.content.generators import expand_template, load_templates

FIXTURES = Path(__file__).resolve().parents[1] / "src" / "studyhelp" / "seed" / "fixtures"
TEMPLATE_DIR = FIXTURES / "content_templates"
PROBLEM_DIR = FIXTURES / "problems"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--class", dest="ncert_class", type=int, default=None)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    outputs: dict[Path, str] = {}
    for template in load_templates(TEMPLATE_DIR):
        if args.ncert_class is not None and template.ncert_ref.ncert_class != args.ncert_class:
            continue
        folder = PROBLEM_DIR / template.ncert_ref.topic.replace(".", "_")
        for problem in expand_template(template):
            payload = problem.model_dump(mode="json", by_alias=True, exclude_none=True)
            outputs[folder / f"{problem.problem_id}.json"] = (
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
            )

    stale = [p for p, text in outputs.items() if not p.exists() or p.read_text("utf-8") != text]
    if args.check:
        for path in stale:
            print(f"stale: {path.relative_to(FIXTURES)}")
        return 1 if stale else 0
    for path in stale:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(outputs[path], encoding="utf-8")
    print(f"{len(outputs)} problems, {len(stale)} written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
