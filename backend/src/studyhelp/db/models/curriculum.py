"""Curriculum registry (ARCHITECTURE.md D93): which book edition a class
uses, its chapters and how each is treated, the skills problems exercise,
and the cross-grade prerequisite graph — plus the per-student mastery
table the student model (D16) reads.

Edition-versioned by design (plan flaw 27): a new NCERT book is a new
`curriculum_editions` row with its own chapters, never an in-place rewrite
of the old one — D82's remap showed what an unversioned edition change
costs."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from studyhelp.db.base import Base


class ChapterTreatment(enum.StrEnum):
    """How the pipeline handles a chapter (the per-grade Phase-0 audit's
    output, confirmed with the founder before content is built)."""

    FULL_STEP = "full_step"
    ANSWER_CHECK = "answer_check"
    STRUCTURED_PROOF = "structured_proof"
    NOT_COVERED = "not_covered"


class CurriculumEdition(Base):
    __tablename__ = "curriculum_editions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    """e.g. `ncert.c05.maths_mela.2025`."""
    board: Mapped[str] = mapped_column(String(32))
    ncert_class: Mapped[int] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(256))
    book_codes: Mapped[str] = mapped_column(String(128))
    """NCERT's own PDF codes, comma-separated (a book can have parts)."""
    first_session: Mapped[str] = mapped_column(String(16))
    """Academic session this edition entered use, e.g. `2025-26`."""
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)


class Chapter(Base):
    __tablename__ = "chapters"
    __table_args__ = (UniqueConstraint("edition_id", "number", name="uq_chapters_edition_number"),)

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    edition_id: Mapped[str] = mapped_column(ForeignKey("curriculum_editions.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(256))
    treatment: Mapped[ChapterTreatment] = mapped_column(
        SqlEnum(
            ChapterTreatment,
            name="chapter_treatment",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
        )
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    """Grade-scoped, e.g. `c07.simple_equations` (or `c05.<legacy slug>`)."""
    ncert_class: Mapped[int] = mapped_column(Integer, index=True)
    topic: Mapped[str] = mapped_column(String(128), index=True)
    """The `ncert_ref.topic` string problems of this skill carry."""
    title: Mapped[str] = mapped_column(String(256))


class SkillChapter(Base):
    """A skill can be taught across chapters (Class 5 measurement spans
    three in Maths Mela, D82)."""

    __tablename__ = "skill_chapters"

    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id"), primary_key=True)
    chapter_id: Mapped[str] = mapped_column(ForeignKey("chapters.id"), primary_key=True)


class SkillPrerequisite(Base):
    """Cross-grade prerequisite edges: a Class 9 error often traces to a
    Class 6–7 gap (plan flaw 10). Read by classification/remediation to
    widen the closed candidate set to prerequisite misconceptions."""

    __tablename__ = "skill_prerequisites"

    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id"), primary_key=True)
    prerequisite_id: Mapped[str] = mapped_column(ForeignKey("skills.id"), primary_key=True)


class StudentSkillMastery(Base):
    """Per-student, per-skill mastery estimate (D16's v1: an explainable
    decaying success rate, not a learned model). This IS the behavioural
    tracking DPDP Rule 10 restricts for children — written only when
    `STUDENT_MODEL_ENABLED` is on, which must stay off until the D18
    parental-consent gate exists."""

    __tablename__ = "student_skill_mastery"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True
    )
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id"), primary_key=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    mastery: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
