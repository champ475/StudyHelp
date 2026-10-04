"""Domain generator modules; importing this package registers them all in
`content/generators.py`'s registry (ARCHITECTURE.md D99)."""

from studyhelp.content.library import arithmetic, bank, data, geometry

__all__ = ["arithmetic", "bank", "data", "geometry"]
