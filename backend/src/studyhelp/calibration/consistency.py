"""Self-consistency confidence for the LLM stages (ARCHITECTURE.md D86).

Groq exposes no token log-probabilities, and the literature this project
relies on (docs/literature_survey.md thread C) finds verbalised LLM
confidence ("rate yourself 0-1") poorly calibrated. The standard black-box
alternative is sampling consistency: ask the same question k times and
measure how often the answers agree (Wang et al. 2023; Manakul et al. 2023;
Xiong et al. 2024, who find it better calibrated than verbalised
confidence).

How it's used here keeps the pipeline's behaviour unchanged:

- Sample 0 is the ordinary temperature-0 call. Its answer is the one the
  pipeline uses — exactly as before this module existed.
- Samples 1..k-1 are the same request at `SELF_CONSISTENCY_TEMPERATURE`,
  run concurrently with sample 0 (so latency is roughly one call, not k).
  They only vote.
- Raw confidence = (# samples whose answer key equals sample 0's) / (# samples
  that returned). A sample that raises is dropped from the denominator and
  logged, never counted as a disagreement or an agreement.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Hashable
from dataclasses import dataclass
from typing import Generic, TypeVar

from studyhelp.logging import get_logger

logger = get_logger(__name__)

RequestT = TypeVar("RequestT")
ResponseT = TypeVar("ResponseT")


@dataclass(frozen=True)
class ConsistencyResult(Generic[ResponseT]):
    primary: ResponseT
    agreeing: int
    """Samples (including the primary) whose answer key matches the primary's."""
    returned: int
    """Samples that returned without raising (always >= 1: the primary)."""

    @property
    def agreement(self) -> float:
        return self.agreeing / self.returned

    @property
    def key(self) -> str:
        return f"{self.agreeing}/{self.returned}"


async def sample_with_consistency(
    call: Callable[[RequestT], Awaitable[ResponseT]],
    *,
    primary_request: RequestT,
    sample_request: RequestT,
    samples: int,
    answer_key: Callable[[ResponseT], Hashable],
    stage: str,
) -> ConsistencyResult[ResponseT]:
    """`primary_request` must be the temperature-0 request; `sample_request`
    the same request at the sampling temperature. A failure of the primary
    call propagates (the pipeline can't proceed without it, same as
    before); failures of the extra samples are tolerated."""
    extra = max(0, samples - 1)
    results = await asyncio.gather(
        call(primary_request),
        *(call(sample_request) for _ in range(extra)),
        return_exceptions=True,
    )
    primary_result = results[0]
    if isinstance(primary_result, BaseException):
        raise primary_result
    primary: ResponseT = primary_result
    primary_key = answer_key(primary)
    agreeing = 1
    returned = 1
    for result in results[1:]:
        if isinstance(result, BaseException):
            logger.warning(
                "self_consistency_sample_failed", stage=stage, error=type(result).__name__
            )
            continue
        returned += 1
        if answer_key(result) == primary_key:
            agreeing += 1
    return ConsistencyResult(primary=primary, agreeing=agreeing, returned=returned)
