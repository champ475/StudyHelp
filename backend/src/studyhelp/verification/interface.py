"""The uniform verifier interface every topic implements.

Called directly by application code as a hard pipeline gate — never a tool
the LLM decides when or how to invoke (ARCHITECTURE.md D1). Adding a topic
means writing a new `StepVerifier` and registering it here; the pipeline
that calls `verify_step()` never changes.
"""

from collections.abc import Callable
from typing import Protocol, runtime_checkable

from studyhelp.schemas.verify import ProblemState, StudentStep, VerifyResult


@runtime_checkable
class StepVerifier(Protocol):
    topic: str

    def verify_step(
        self, problem_state: ProblemState, student_step: StudentStep
    ) -> VerifyResult: ...


class VerifierRegistry:
    def __init__(self) -> None:
        self._verifiers: dict[str, StepVerifier] = {}
        self._default_factory: Callable[[str], StepVerifier] | None = None

    def register(self, verifier: StepVerifier) -> None:
        self._verifiers[verifier.topic] = verifier

    def set_default_factory(self, factory: Callable[[str], StepVerifier]) -> None:
        """Every topic without an explicitly registered verifier gets one
        built by `factory` — the generic engine verifier (D91), so a new
        Class 6–12 topic needs fixtures, not a registry line. The engine
        verifier fails closed on any node without a check spec, so an
        unknown Class-5-style topic can't silently pass through it."""
        self._default_factory = factory

    def get(self, topic: str) -> StepVerifier:
        verifier = self._verifiers.get(topic)
        if verifier is not None:
            return verifier
        if self._default_factory is not None:
            verifier = self._default_factory(topic)
            self._verifiers[topic] = verifier
            return verifier
        raise KeyError(f"No verifier registered for topic '{topic}'")


registry = VerifierRegistry()
