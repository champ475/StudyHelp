"""Curriculum registry and student-model reads/writes (ARCHITECTURE.md D93)."""

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from studyhelp.curriculum.ids import is_grade_scoped, qualified_topic
from studyhelp.db.models import SessionModel, Skill, StudentSkillMastery, User

MASTERY_DECAY = 0.7
"""Decaying success rate (D16's explainable v1 student model): each new
attempt moves mastery 30% of the way toward 1 (correct) or 0 (wrong), so
recent evidence dominates without one slip erasing a history."""


def skill_id_for(topic: str, ncert_class: int) -> str:
    """Grade-scoped topics (`c07.simple_equations`) are their own skill id;
    legacy Class 5 slugs map to `c05.<slug>` (`seed/fixtures/curriculum`)."""
    return topic if is_grade_scoped(topic) else qualified_topic(ncert_class, topic)


async def get_session_grade(session: AsyncSession, session_id: uuid.UUID) -> int | None:
    stmt = (
        select(User.grade)
        .join(SessionModel, SessionModel.user_id == User.id)
        .where(SessionModel.id == session_id)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_session_user_id(session: AsyncSession, session_id: uuid.UUID) -> uuid.UUID | None:
    stmt = select(SessionModel.user_id).where(SessionModel.id == session_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def record_skill_attempt(
    session: AsyncSession, *, user_id: uuid.UUID, skill_id: str, correct: bool
) -> None:
    """Upsert one attempt into `student_skill_mastery`. Silently a no-op
    for a skill the registry doesn't know (content can exist before its
    curriculum row is seeded)."""
    known = await session.scalar(select(Skill.id).where(Skill.id == skill_id))
    if known is None:
        return
    outcome = 1.0 if correct else 0.0
    stmt = pg_insert(StudentSkillMastery).values(
        user_id=user_id,
        skill_id=skill_id,
        attempts=1,
        correct=int(correct),
        mastery=(1 - MASTERY_DECAY) * outcome,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["user_id", "skill_id"],
        set_={
            "attempts": StudentSkillMastery.attempts + 1,
            "correct": StudentSkillMastery.correct + int(correct),
            "mastery": StudentSkillMastery.mastery * MASTERY_DECAY + (1 - MASTERY_DECAY) * outcome,
        },
    )
    await session.execute(stmt)
