"""Twelve-factor config: everything comes from environment variables.

No secrets have defaults beyond the local-dev docker-compose values already
documented in `.env.example` (ARCHITECTURE.md — no real secrets committed).
"""

from functools import lru_cache
from typing import Literal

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
    readability_max_grade: float = 5.0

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
    score observed and above the mismatched control."""


@lru_cache
def get_settings() -> Settings:
    return Settings()
