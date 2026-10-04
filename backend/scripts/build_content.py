"""Build every class's content fixtures from its spec (ARCHITECTURE.md D99).

For each `content/classes/cNN.py` spec:
  1. emit curriculum / step_types / misconception_bank / malrules /
     content_templates / rag_manifests fixtures,
  2. expand its templates into problem fixtures (CAS-validated),
  3. cross-check: every problem node's step type and every misconception's
     step type is declared by its topic; every malrule names a known
     transform and misconception; every prerequisite is a known skill.
Files a spec no longer produces are removed (or reported with --check).

Run from `backend/`:  python scripts/build_content.py [--class 7] [--check]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from studyhelp.classification.malrules import TRANSFORMS
from studyhelp.content.classes import CLASSES
from studyhelp.content.generators import Template, expand_template
from studyhelp.content.spec import ClassSpec, emit_class

FIXTURES = Path(__file__).resolve().parents[1] / "src" / "studyhelp" / "seed" / "fixtures"


def _class_outputs(spec: ClassSpec) -> dict[Path, str]:
    outputs = {FIXTURES / rel: text for rel, text in emit_class(spec).items()}
    declared = {spec.topic_id(t.slug): set(t.step_types) for t in spec.topics}
    for topic in spec.topics:
        known = {m.key for m in topic.misconceptions}
        for m in topic.misconceptions:
            if m.step_type not in topic.step_types:
                raise SystemExit(f"{topic.slug}.{m.key}: step type {m.step_type} not declared")
        for r in topic.malrules:
            if r.transform not in TRANSFORMS:
                raise SystemExit(f"{topic.slug}.{r.key}: unknown transform {r.transform}")
            if r.misconception not in known:
                raise SystemExit(f"{topic.slug}.{r.key}: unknown misconception {r.misconception}")

    known_skills = {other.topic_id(t.slug) for other in CLASSES.values() for t in other.topics}
    for path in (FIXTURES / "curriculum").glob("class*.json"):
        known_skills |= {s["id"] for s in json.loads(path.read_text(encoding="utf-8"))["skills"]}
    for topic in spec.topics:
        unknown = [p for p in topic.prerequisites if p not in known_skills]
        if unknown:
            raise SystemExit(f"{topic.slug}: unknown prerequisites {unknown}")

    nn = f"{spec.ncert_class:02d}"
    for rel, text in emit_class(spec).items():
        if not rel.startswith(f"content_templates/class{nn}/"):
            continue
        template = Template.model_validate(json.loads(text))
        folder = FIXTURES / "problems" / template.ncert_ref.topic.replace(".", "_")
        for problem in expand_template(template):
            for node in problem.step_graph:
                if node.type not in declared[problem.ncert_ref.topic]:
                    raise SystemExit(
                        f"{problem.problem_id}/{node.step_id}: step type {node.type} "
                        f"not declared for {problem.ncert_ref.topic}"
                    )
            payload = problem.model_dump(mode="json", by_alias=True, exclude_none=True)
            outputs[folder / f"{problem.problem_id}.json"] = (
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
            )
    return outputs


def _owned_existing(spec: ClassSpec) -> set[Path]:
    nn = f"{spec.ncert_class:02d}"
    owned: set[Path] = set()
    owned |= set((FIXTURES / "content_templates" / f"class{nn}").glob("*.json"))
    owned |= set((FIXTURES / "problems").glob(f"c{nn}_*/*.json"))
    for name in (
        f"curriculum/class{nn}.json",
        f"step_types/c{nn}.json",
        f"misconception_bank/c{nn}.json",
        f"malrules/c{nn}.json",
        f"rag_manifests/class{nn}.json",
    ):
        if (FIXTURES / name).exists():
            owned.add(FIXTURES / name)
    return owned


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--class", dest="ncert_class", type=int, default=None)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    stale: list[str] = []
    written = 0
    for number, spec in sorted(CLASSES.items()):
        if args.ncert_class is not None and number != args.ncert_class:
            continue
        outputs = _class_outputs(spec)
        for path, text in outputs.items():
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(f"stale: {path.relative_to(FIXTURES)}")
                if not args.check:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text, encoding="utf-8")
                    written += 1
        for path in sorted(_owned_existing(spec) - set(outputs)):
            stale.append(f"orphan: {path.relative_to(FIXTURES)}")
            if not args.check:
                path.unlink()
        problems = sum(1 for p in outputs if "problems" in p.parts)
        print(f"class {number}: {len(outputs)} files ({problems} problems)")

    if args.check:
        for line in stale:
            print(line)
        return 1 if stale else 0
    print(f"{written} written, {sum(1 for s in stale if s.startswith('orphan'))} orphans removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
