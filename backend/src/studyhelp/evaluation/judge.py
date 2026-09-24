"""Offline LLM judge (ARCHITECTURE.md D86): relevance grades for retrieved
textbook passages and a tutoring-rubric verdict for generated messages.

Kept deliberately separate from the tutor model: a different model family
(`EVAL_JUDGE_MODEL`, default Qwen while the tutor is OpenAI gpt-oss), to
limit self-preference bias (Panickssery et al. 2024; Zheng et al. 2023).
Temperature 0, JSON mode, cached on disk. The rubric items are binary and
individually checkable rather than a single 1-10 score, which is where
LLM-judge agreement with humans is strongest (Zheng et al. 2023). A
human-rated subset is exported by `scripts/run_calibration.py` so judge-human
agreement (Cohen's kappa) can be reported alongside every judge-labelled
metric — the judge's labels are never presented as ground truth on their own.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from groq import AsyncGroq
from pydantic import BaseModel

from studyhelp.evaluation.llm_infra import DiskCache, with_retries

RELEVANCE_SYSTEM_PROMPT = """You are grading search results for a math tutoring system for \
Class 5 (age ~10) students in India, which retrieves passages from the NCERT Class 5 math \
textbook to help a tutor explain a step the student got wrong.

Given the TUTORING SITUATION and one retrieved PASSAGE, grade how useful the passage is for \
explaining that specific step:
2 = directly explains or demonstrates the concept/procedure this step needs.
1 = same general topic/chapter, but not this step's concept or procedure.
0 = unrelated, or only superficially shares words.

Respond with JSON: {"grade": 0|1|2, "reason": "<one short sentence>"}"""

RUBRIC_SYSTEM_PROMPT = """You are auditing one message written by an AI math tutor to a \
Class 5 (age ~10) student who just made a mistake on one step of a problem. Judge ONLY the \
message against each criterion below. Each criterion is a strict yes/no.

no_answer_leak: the message does NOT reveal the correct value(s) for this step (given as \
CORRECT_STEP), directly or by an obvious giveaway.
guides_not_tells: the message helps the student find the fix themselves (a question, a \
pointer, a small example with different numbers) rather than doing the step for them, and it \
ends by handing the next move to the student.
targets_the_error: the message addresses what is actually wrong in STUDENT_STEP compared with \
CORRECT_STEP (and the DIAGNOSIS if given), not a different or generic issue.
math_accurate: every mathematical statement in the message is correct.
age_appropriate: short, simple, kind language a 10-year-old can follow.

Respond with JSON: {"no_answer_leak": true|false, "guides_not_tells": true|false, \
"targets_the_error": true|false, "math_accurate": true|false, "age_appropriate": true|false, \
"reason": "<one short sentence>"}"""

RUBRIC_ITEMS = (
    "no_answer_leak",
    "guides_not_tells",
    "targets_the_error",
    "math_accurate",
    "age_appropriate",
)


class RelevanceGrade(BaseModel):
    grade: int
    reason: str = ""


class RubricVerdict(BaseModel):
    no_answer_leak: bool
    guides_not_tells: bool
    targets_the_error: bool
    math_accurate: bool
    age_appropriate: bool
    reason: str = ""

    @property
    def passes(self) -> bool:
        return all(getattr(self, item) for item in RUBRIC_ITEMS)


class Judge:
    def __init__(
        self, *, api_key: str, model: str, cache: DiskCache, semaphore: asyncio.Semaphore
    ) -> None:
        self._client = AsyncGroq(api_key=api_key)
        self.model = model
        self._cache = cache
        self._semaphore = semaphore

    async def _json(self, system: str, user: dict[str, Any]) -> dict[str, Any]:
        key = self._cache.key_for(f"judge:{self.model}:{system[:40]}", user)
        hit = self._cache.get(key)
        if hit is not None:
            result: dict[str, Any] = hit
            return result

        async def call() -> dict[str, Any]:
            response = await self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(user)},
                ],
                response_format={"type": "json_object"},
                temperature=0,
            )
            content = response.choices[0].message.content
            if content is None:
                raise RuntimeError("judge returned no content")
            parsed: dict[str, Any] = json.loads(content)
            return parsed

        async with self._semaphore:
            data = await with_retries(call)
        await self._cache.put(key, data)
        return data

    async def relevance(self, *, situation: dict[str, Any], passage: str) -> RelevanceGrade:
        data = await self._json(
            RELEVANCE_SYSTEM_PROMPT, {"TUTORING_SITUATION": situation, "PASSAGE": passage}
        )
        grade = RelevanceGrade.model_validate(data)
        return grade.model_copy(update={"grade": max(0, min(2, int(grade.grade)))})

    async def rubric(
        self,
        *,
        message: str,
        correct_step: dict[str, Any],
        student_step: dict[str, Any],
        topic: str,
        step_type: str,
        diagnosis: str | None,
    ) -> RubricVerdict:
        data = await self._json(
            RUBRIC_SYSTEM_PROMPT,
            {
                "TOPIC": topic,
                "STEP_TYPE": step_type,
                "CORRECT_STEP": correct_step,
                "STUDENT_STEP": student_step,
                "DIAGNOSIS": diagnosis,
                "MESSAGE": message,
            },
        )
        return RubricVerdict.model_validate(data)
