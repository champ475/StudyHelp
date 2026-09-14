"""Textbook-edition remap (ARCHITECTURE.md D82): problems.ncert_chapter and
ncert_chapter_title become nullable -- three topics (subtraction_with_
borrowing, decimals, boxes_sketches) have no counterpart chapter in the
current "Maths Mela" edition, and forcing a value there would misrepresent
that as a real citation. Adds ncert_chapter_legacy / ncert_chapter_title_legacy
to preserve the pre-D82 "Math-Magic" edition reference as an audit trail.

Revision ID: 0004
Revises: 0003
Create Date: 2026-09-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("problems", "ncert_chapter", existing_type=sa.Integer(), nullable=True)
    op.alter_column(
        "problems", "ncert_chapter_title", existing_type=sa.String(length=256), nullable=True
    )
    op.add_column("problems", sa.Column("ncert_chapter_legacy", sa.Integer(), nullable=True))
    op.add_column(
        "problems",
        sa.Column("ncert_chapter_title_legacy", sa.String(length=256), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("problems", "ncert_chapter_title_legacy")
    op.drop_column("problems", "ncert_chapter_legacy")
    op.alter_column(
        "problems", "ncert_chapter_title", existing_type=sa.String(length=256), nullable=False
    )
    op.alter_column("problems", "ncert_chapter", existing_type=sa.Integer(), nullable=False)
