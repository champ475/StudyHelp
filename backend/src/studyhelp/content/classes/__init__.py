"""Class content specs, one module per class (ARCHITECTURE.md D99)."""

from studyhelp.content.classes import c06, c07, c08, c09, c10, c11, c12
from studyhelp.content.spec import ClassSpec

CLASSES: dict[int, ClassSpec] = {
    spec.ncert_class: spec
    for spec in (c06.SPEC, c07.SPEC, c08.SPEC, c09.SPEC, c10.SPEC, c11.SPEC, c12.SPEC)
}

__all__ = ["CLASSES"]
