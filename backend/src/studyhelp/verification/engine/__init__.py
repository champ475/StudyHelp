"""Generic step verification for Classes 6–12 (ARCHITECTURE.md D91): one
verifier for every engine topic, driven by each node's `StepCheckSpec`
instead of a hand-written per-topic module."""

from studyhelp.verification.engine.protection import protected_math_for_node, visible_numbers_for
from studyhelp.verification.engine.validation import validate_engine_problem
from studyhelp.verification.engine.verifier import EngineVerifier

__all__ = [
    "EngineVerifier",
    "protected_math_for_node",
    "validate_engine_problem",
    "visible_numbers_for",
]
