"""Per-class content specs (ARCHITECTURE.md D99): one reviewable Python
module per class (`content/classes/cNN.py`) declares everything the
pipeline needs for that class — the edition and its chapters with their
treatment tier, the skills (grade-scoped topics) with cross-grade
prerequisites, each topic's step types, misconception-bank entries,
topic malrules, problem templates, and the textbook-file mapping for RAG.

`emit_class()` turns a spec into the ordinary fixture files every loader
already reads (curriculum, step_types, misconception_bank, malrules,
content_templates, rag_manifests). `scripts/build_content.py` writes them
and expands the templates into problems; CI checks they're up to date.
Content is authored once, here, instead of across six JSON trees.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

Treatment = str  # "full_step" | "answer_check" | "structured_proof" | "not_covered"


@dataclass(frozen=True)
class Misconception:
    key: str
    step_type: str
    mindset: str
    strategy: str
    tutor: str
    student: str
    source: str = "Topic-authored from the NCERT chapter; no direct literature-survey citation."


@dataclass(frozen=True)
class Malrule:
    key: str
    transform: str
    kinds: tuple[str, ...]
    misconception: str
    citation: str


@dataclass(frozen=True)
class Template:
    generator: str
    count: int
    seed: int
    params: dict[str, Any] = field(default_factory=dict)
    suffix: str = ""


@dataclass(frozen=True)
class Topic:
    slug: str
    title: str
    chapter: int
    step_types: dict[str, str]
    """step type key -> student-facing hint (shown as the input placeholder)."""
    templates: tuple[Template, ...]
    misconceptions: tuple[Misconception, ...] = ()
    malrules: tuple[Malrule, ...] = ()
    prerequisites: tuple[str, ...] = ()
    extra_chapters: tuple[int, ...] = ()


@dataclass(frozen=True)
class Chapter:
    number: int
    title: str
    treatment: Treatment
    file: str
    notes: str | None = None


@dataclass(frozen=True)
class ClassSpec:
    ncert_class: int
    edition_id: str
    book_title: str
    book_codes: tuple[str, ...]
    first_session: str
    citation_prefix: str
    chapters: tuple[Chapter, ...]
    topics: tuple[Topic, ...]

    def topic_id(self, slug: str) -> str:
        return f"c{self.ncert_class:02d}.{slug}"

    def chapter(self, number: int) -> Chapter:
        return next(c for c in self.chapters if c.number == number)


def _dump(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def emit_class(spec: ClassSpec) -> dict[str, str]:
    """Relative fixture path -> file text, for every fixture this class owns."""
    nn = f"{spec.ncert_class:02d}"
    files: dict[str, str] = {}

    files[f"curriculum/class{nn}.json"] = _dump(
        {
            "id": spec.edition_id,
            "board": "cbse",
            "ncert_class": spec.ncert_class,
            "title": spec.book_title,
            "book_codes": list(spec.book_codes),
            "first_session": spec.first_session,
            "is_current": True,
            "chapters": [
                {
                    "number": c.number,
                    "title": c.title,
                    "treatment": c.treatment,
                    **({"notes": c.notes} if c.notes else {}),
                }
                for c in spec.chapters
            ],
            "skills": [
                {
                    "id": spec.topic_id(t.slug),
                    "topic": spec.topic_id(t.slug),
                    "title": t.title,
                    "chapters": [t.chapter, *t.extra_chapters],
                    "prerequisites": list(t.prerequisites),
                }
                for t in spec.topics
            ],
        }
    )

    files[f"step_types/c{nn}.json"] = _dump(
        [
            {
                "topic": spec.topic_id(t.slug),
                "step_type_key": key,
                "description": hint,
                "structured_input_schema": {},
            }
            for t in spec.topics
            for key, hint in t.step_types.items()
        ]
    )

    files[f"misconception_bank/c{nn}.json"] = _dump(
        [
            {
                "id": f"{spec.topic_id(t.slug)}.{m.key}",
                "topic": spec.topic_id(t.slug),
                "step_type": m.step_type,
                "bug_signature": None,
                "typical_mindset": m.mindset,
                "explanation_strategy": m.strategy,
                "example_dialogue": [
                    {"role": "tutor", "text": m.tutor},
                    {"role": "student", "text": m.student},
                ],
                "source": m.source,
            }
            for t in spec.topics
            for m in t.misconceptions
        ]
    )

    files[f"malrules/c{nn}.json"] = _dump(
        [
            {
                "id": f"{spec.topic_id(t.slug)}.{r.key}",
                "bug_code": f"C{nn}-{t.slug}-{r.key}",
                "transform": r.transform,
                "topics": [spec.topic_id(t.slug)],
                "applies_to_kinds": list(r.kinds),
                "misconception_id": f"{spec.topic_id(t.slug)}.{r.misconception}",
                "typical_mindset": next(
                    m.mindset for m in t.misconceptions if m.key == r.misconception
                ),
                "citation": r.citation,
            }
            for t in spec.topics
            for r in t.malrules
        ]
    )

    for t in spec.topics:
        chapter = spec.chapter(t.chapter)
        for index, template in enumerate(t.templates):
            suffix = template.suffix or (f"{index + 1}" if len(t.templates) > 1 else "")
            template_id = spec.topic_id(t.slug) + (f".{suffix}" if suffix else "")
            files[f"content_templates/class{nn}/{t.slug}{'_' + suffix if suffix else ''}.json"] = (
                _dump(
                    {
                        "template_id": template_id,
                        "generator": template.generator,
                        "count": template.count,
                        "seed": template.seed,
                        "ncert_ref": {
                            "class": spec.ncert_class,
                            "chapter": chapter.number,
                            "chapter_title": chapter.title,
                            "topic": spec.topic_id(t.slug),
                        },
                        "params": template.params,
                    }
                )
            )

    files[f"rag_manifests/class{nn}.json"] = _dump(
        {
            "ncert_class": spec.ncert_class,
            "edition_id": spec.edition_id,
            "citation_prefix": spec.citation_prefix,
            "textbook_subdir": f"class{nn}",
            "chapters": {str(c.number): {"title": c.title, "file": c.file} for c in spec.chapters},
            "topics": {spec.topic_id(t.slug): [t.chapter, *t.extra_chapters] for t in spec.topics},
        }
    )
    return files
