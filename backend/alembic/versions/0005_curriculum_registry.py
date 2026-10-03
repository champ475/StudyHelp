"""Curriculum registry + student grade + skill mastery (ARCHITECTURE.md D93).

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_TREATMENTS = ("full_step", "answer_check", "structured_proof", "not_covered")


def upgrade() -> None:
    op.create_table(
        "curriculum_editions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("board", sa.String(length=32), nullable=False),
        sa.Column("ncert_class", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("book_codes", sa.String(length=128), nullable=False),
        sa.Column("first_session", sa.String(length=16), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_curriculum_editions_ncert_class", "curriculum_editions", ["ncert_class"])

    treatment = postgresql.ENUM(*_TREATMENTS, name="chapter_treatment")
    treatment.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "chapters",
        sa.Column("id", sa.String(length=96), primary_key=True),
        sa.Column(
            "edition_id",
            sa.String(length=64),
            sa.ForeignKey("curriculum_editions.id"),
            nullable=False,
        ),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column(
            "treatment",
            postgresql.ENUM(*_TREATMENTS, name="chapter_treatment", create_type=False),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.UniqueConstraint("edition_id", "number", name="uq_chapters_edition_number"),
    )
    op.create_index("ix_chapters_edition_id", "chapters", ["edition_id"])

    op.create_table(
        "skills",
        sa.Column("id", sa.String(length=128), primary_key=True),
        sa.Column("ncert_class", sa.Integer(), nullable=False),
        sa.Column("topic", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
    )
    op.create_index("ix_skills_ncert_class", "skills", ["ncert_class"])
    op.create_index("ix_skills_topic", "skills", ["topic"])

    op.create_table(
        "skill_chapters",
        sa.Column("skill_id", sa.String(length=128), sa.ForeignKey("skills.id"), primary_key=True),
        sa.Column(
            "chapter_id", sa.String(length=96), sa.ForeignKey("chapters.id"), primary_key=True
        ),
    )
    op.create_table(
        "skill_prerequisites",
        sa.Column("skill_id", sa.String(length=128), sa.ForeignKey("skills.id"), primary_key=True),
        sa.Column(
            "prerequisite_id",
            sa.String(length=128),
            sa.ForeignKey("skills.id"),
            primary_key=True,
        ),
        sa.CheckConstraint("skill_id <> prerequisite_id", name="ck_skill_prereq_not_self"),
    )

    op.add_column("users", sa.Column("grade", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_users_grade_range", "users", "grade IS NULL OR (grade >= 5 AND grade <= 12)"
    )

    op.create_table(
        "student_skill_mastery",
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), primary_key=True
        ),
        sa.Column("skill_id", sa.String(length=128), sa.ForeignKey("skills.id"), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("correct", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("mastery", sa.Float(), nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("student_skill_mastery")
    op.drop_constraint("ck_users_grade_range", "users", type_="check")
    op.drop_column("users", "grade")
    op.drop_table("skill_prerequisites")
    op.drop_table("skill_chapters")
    op.drop_index("ix_skills_topic", table_name="skills")
    op.drop_index("ix_skills_ncert_class", table_name="skills")
    op.drop_table("skills")
    op.drop_index("ix_chapters_edition_id", table_name="chapters")
    op.drop_table("chapters")
    postgresql.ENUM(name="chapter_treatment").drop(op.get_bind(), checkfirst=True)
    op.drop_index("ix_curriculum_editions_ncert_class", table_name="curriculum_editions")
    op.drop_table("curriculum_editions")
