"""Twelve-factor config: everything comes from environment variables.

No secrets have defaults beyond the local-dev docker-compose values already
documented in `.env.example` (ARCHITECTURE.md — no real secrets committed).
"""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://studyhelp:studyhelp@localhost:5432/studyhelp"
    redis_url: str = "redis://localhost:6379/0"

    llm_provider: Literal["mock", "groq"] = "mock"
    groq_api_key: str | None = None
    groq_model: str | None = None

    dialogue_turn_budget: int = 4
    readability_max_grade: float | None = None
    """Operator-wide override of the Flesch-Kincaid ceiling. Unset (the
    default), each message is gated at its student's grade-band ceiling
    (`curriculum/profiles.py` — 5.0 for Class 5, as before; ARCHITECTURE.md
    D89)."""

    @field_validator("readability_max_grade", mode="before")
    @classmethod
    def _blank_means_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    rag_corpus_dir: str = "src/studyhelp/seed/fixtures/rag_corpus"
    rag_index_dir: str = "src/studyhelp/seed/fixtures/rag_index"
    rag_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    """Local, offline embedding model (ARCHITECTURE.md D83) — no new API key,
    consistent with the existing Groq-only/no-OpenAI-or-Anthropic-direct
    stance. Small enough (~80MB) to run comfortably in the API container."""
    rag_confidence_threshold: float = 0.3
    """Minimum top-1 cosine similarity for a retrieved passage to be passed
    to generate() as `textbook_context`. Below this, retrieval returns no
    context rather than force-fitting a weak match (ARCHITECTURE.md D83,
    same bias-toward-false-negative pattern as D2's verifier thresholds).
    Empirically calibrated, not a round-number guess: measured directly
    against the built corpus (`sentence-transformers/all-MiniLM-L6-v2`),
    genuinely on-topic queries scored 0.34-0.56 against this PDF-extracted,
    notation-heavy textbook corpus (clean prose solution-bank passages score
    higher, ~0.57-0.82), while a deliberately mismatched-topic control
    scored 0.12 — 0.3 sits with comfortable margin below every on-topic
    score observed and above the mismatched control.

    Now only the *fallback* (ARCHITECTURE.md D86): when the calibration
    artifact carries a data-derived threshold (lowest cosine whose
    isotonic-calibrated relevance reaches the target precision, fitted by
    `scripts/run_calibration.py`), that value is used instead — see
    `calibration/artifact.py::rag_threshold()`."""
    rag_confidence_threshold_override: float | None = None
    """Explicit operator pin for the retrieval threshold. When set it beats
    both the artifact's data-derived threshold and the fallback above."""

    calibration_artifact_path: str = "src/studyhelp/seed/fixtures/calibration/calibration.json"
    """Committed, reviewed calibration artifact (ARCHITECTURE.md D86),
    written only by `scripts/run_calibration.py`. Relative to backend/."""

    student_model_enabled: bool = False
    """Write per-student skill mastery (`student_skill_mastery`, D93). This
    is behavioural tracking of children's data (DPDP Rule 10), so it is
    OFF by default and must stay off for any real student until the
    verifiable-parental-consent gate (ARCHITECTURE.md D18) exists."""

    self_consistency_samples: int = 3
    """k for self-consistency confidence on the LLM stages (classify's LLM
    fallback and decide; ARCHITECTURE.md D86). Sample 0 is the usual
    temperature-0 call whose answer the pipeline actually uses; samples
    1..k-1 run in parallel at `self_consistency_temperature` and only
    measure agreement. k=1 disables sampling (raw agreement is then 1/1)."""
    self_consistency_temperature: float = 0.7

    eval_judge_model: str = "qwen/qwen3.8-27b"
    """Groq model used as the offline LLM judge (relevance labels, generate
    rubric, RAGAS metrics). Deliberately a different model family (Alibaba
    Qwen) from the tutor model (`GROQ_MODEL`, OpenAI gpt-oss) to limit
    self-preference bias (Panickssery et al. 2024) — the only other
    general-purpose family this Groq account can reach (checked 2026-09-24).
    Never used on the live request path."""


@lru_cache
def get_settings() -> Settings:
    return Settings()
