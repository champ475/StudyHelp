"""Class content specs, one module per class (ARCHITECTURE.md D99)."""

from studyhelp.content.classes import c06
from studyhelp.content.spec import ClassSpec

CLASSES: dict[int, ClassSpec] = {spec.ncert_class: spec for spec in (c06.SPEC,)}

__all__ = ["CLASSES"]
