"""Domain generator modules; importing this package registers them all in
`content/generators.py`'s registry (ARCHITECTURE.md D99)."""

from studyhelp.content.library import (
    algebra7,
    arithmetic,
    bank,
    class8,
    data,
    geometry,
    numbers7,
)

__all__ = ["algebra7", "arithmetic", "bank", "class8", "data", "geometry", "numbers7"]
