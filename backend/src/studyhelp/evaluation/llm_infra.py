"""LLM plumbing for the offline evaluation runs: a disk cache (so a long,
rate-limited calibration run can be stopped and resumed without paying for
the same call twice) and retry-with-backoff on provider rate limits.

The cache key includes an occurrence counter per identical request, so the
k identical self-consistency samples of one run stay k *independent* calls —
never one cached answer replayed k times, which would fake full agreement.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
from collections import Counter
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from studyhelp.llm.client import (
    ClassifyRequest,
    ClassifyResponse,
    DecideRequest,
    DecideResponse,
    GenerateRequest,
    GenerateResponse,
    LLMClient,
)
from studyhelp.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")
ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


def _is_rate_limit(exc: BaseException) -> bool:
    status = getattr(exc, "status_code", None)
    return status == 429 or "rate limit" in str(exc).lower()


def _retry_after_seconds(exc: BaseException) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    value = headers.get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


async def with_retries(
    fn: Callable[[], Awaitable[T]], *, attempts: int = 8, base_delay: float = 2.0
) -> T:
    """Retries rate limits and transient JSON/validation failures with
    exponential backoff + jitter; honours `retry-after` when present."""
    for attempt in range(attempts):
        try:
            return await fn()
        except Exception as exc:  # noqa: BLE001 - provider errors are heterogeneous
            if attempt == attempts - 1:
                raise
            delay = _retry_after_seconds(exc) if _is_rate_limit(exc) else None
            if delay is None:
                delay = base_delay * (2**attempt) + random.uniform(0, 1)
            logger.warning(
                "eval_llm_retry",
                attempt=attempt,
                delay=round(delay, 1),
                error=type(exc).__name__,
                detail=str(exc)[:200],
            )
            await asyncio.sleep(min(delay, 90.0))
    raise AssertionError("unreachable")


class DiskCache:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._store: dict[str, Any] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    self._store[row["key"]] = row["value"]
        self._occurrences: Counter[str] = Counter()
        self._lock = asyncio.Lock()

    def key_for(self, namespace: str, payload: Any) -> str:
        """Stable per (namespace, payload, occurrence-within-this-run)."""
        digest = hashlib.sha256(
            json.dumps([namespace, payload], sort_keys=True, default=str).encode()
        ).hexdigest()
        self._occurrences[digest] += 1
        return f"{digest}#{self._occurrences[digest]}"

    def get(self, key: str) -> Any | None:
        return self._store.get(key)

    async def put(self, key: str, value: Any) -> None:
        async with self._lock:
            self._store[key] = value
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"key": key, "value": value}) + "\n")


class CachedLLMClient:
    """`LLMClient` wrapper for evaluation runs: bounded concurrency, retries,
    disk cache. Records every decide/generate exchange for the harness."""

    def __init__(
        self,
        inner: LLMClient,
        *,
        cache: DiskCache,
        namespace: str,
        semaphore: asyncio.Semaphore,
    ) -> None:
        """One instance per evaluated case (so `decide_log`/`generate_log`
        belong to that case alone); `cache` and `semaphore` are shared
        across the whole run."""
        self._inner = inner
        self._cache = cache
        self._namespace = namespace
        self._semaphore = semaphore
        self.decide_log: list[tuple[DecideRequest, DecideResponse]] = []
        self.generate_log: list[tuple[GenerateRequest, GenerateResponse]] = []

    async def _cached(
        self,
        method: str,
        request: BaseModel,
        response_type: type[ResponseModel],
        call: Callable[[], Awaitable[ResponseModel]],
    ) -> ResponseModel:
        key = self._cache.key_for(f"{self._namespace}:{method}", request.model_dump(mode="json"))
        hit = self._cache.get(key)
        if hit is not None:
            return response_type.model_validate(hit)
        async with self._semaphore:
            response = await with_retries(call)
        await self._cache.put(key, response.model_dump(mode="json"))
        return response

    async def classify(self, request: ClassifyRequest) -> ClassifyResponse:
        return await self._cached(
            "classify", request, ClassifyResponse, lambda: self._inner.classify(request)
        )

    async def decide(self, request: DecideRequest) -> DecideResponse:
        response = await self._cached(
            "decide", request, DecideResponse, lambda: self._inner.decide(request)
        )
        self.decide_log.append((request, response))
        return response

    async def generate(self, request: GenerateRequest) -> GenerateResponse:
        response = await self._cached(
            "generate", request, GenerateResponse, lambda: self._inner.generate(request)
        )
        self.generate_log.append((request, response))
        return response
