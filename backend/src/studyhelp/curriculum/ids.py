"""Grade-scoped topic ids (ARCHITECTURE.md D93): Classes 6–12 topics are
`c<NN>.<slug>` (e.g. `c07.simple_equations`), so the same chapter name in
two classes can never collide. Class 5's 14 pre-scale-up slugs stay
unqualified and are mapped to `c05.<slug>` skills by the registry."""

import re

_SCOPED = re.compile(r"^c(\d{2})\.([a-z0-9_]+)$")


def is_grade_scoped(topic: str) -> bool:
    return _SCOPED.match(topic) is not None


def class_of_topic(topic: str) -> int | None:
    match = _SCOPED.match(topic)
    return int(match.group(1)) if match else None


def topic_slug(topic: str) -> str:
    match = _SCOPED.match(topic)
    return match.group(2) if match else topic


def qualified_topic(student_class: int, slug: str) -> str:
    return f"c{student_class:02d}.{slug}"
