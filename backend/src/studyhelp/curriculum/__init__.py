"""Curriculum-level concepts shared across the pipeline: grade bands and
their profiles (`profiles.py`), and grade-scoped topic ids (`ids.py`)."""

from studyhelp.curriculum.profiles import (
    DEFAULT_CLASS,
    GradeProfile,
    band_for_class,
    profile_for_class,
)

__all__ = ["DEFAULT_CLASS", "GradeProfile", "band_for_class", "profile_for_class"]
