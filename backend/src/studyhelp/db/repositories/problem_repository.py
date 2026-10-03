"""Thin data-access layer: DB row <-> domain schema mapping. Application
code (routes, orchestrator) talks to `schemas.step_schema.Problem`, never
to the ORM row directly — keeps the DB representation free to evolve
without leaking into pipeline code."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from studyhelp.db.models import ProblemModel
from studyhelp.schemas.step_schema import AltPath, NcertRef, Problem, StepNode


class ProblemSummary:
    """One row of the GET /problems catalog -- just enough for a chapter ->
    problem picker UI, never the step graph or answer data (that stays
    behind GET /problems/{id}'s already-sanitized PublicProblem)."""

    def __init__(
        self,
        problem_id: str,
        ncert_ref: NcertRef,
        display_label: str,
        ncert_ref_legacy: NcertRef | None = None,
    ) -> None:
        self.problem_id = problem_id
        self.ncert_ref = ncert_ref
        self.ncert_ref_legacy = ncert_ref_legacy
        self.display_label = display_label


async def list_problems(session: AsyncSession) -> list[ProblemSummary]:
    """Ordered by chapter then problem_id so the catalog endpoint doesn't
    need to re-sort -- cheap column-only query, no step_graph JSONB pulled
    for 140 rows. `ncert_chapter` is nullable (ARCHITECTURE.md D82 — three
    topics have no current-edition chapter); Postgres sorts NULLs last in
    ascending order by default, so those rows simply cluster at the end."""
    stmt = select(
        ProblemModel.id,
        ProblemModel.ncert_class,
        ProblemModel.ncert_chapter,
        ProblemModel.ncert_chapter_title,
        ProblemModel.ncert_chapter_legacy,
        ProblemModel.ncert_chapter_title_legacy,
        ProblemModel.topic,
        ProblemModel.display_label,
    )
    # Retired problems (`is_active=False`) leave the catalog but keep their
    # rows, because the event log (the research dataset) references them.
    # Ordered by class first now that the catalog spans Classes 5-12 (D93).
    stmt = stmt.where(ProblemModel.is_active.is_(True)).order_by(
        ProblemModel.ncert_class, ProblemModel.ncert_chapter, ProblemModel.id
    )
    rows = (await session.execute(stmt)).all()
    return [
        ProblemSummary(
            problem_id=row.id,
            ncert_ref=NcertRef(
                ncert_class=row.ncert_class,
                chapter=row.ncert_chapter,
                chapter_title=row.ncert_chapter_title,
                topic=row.topic,
            ),
            ncert_ref_legacy=NcertRef(
                ncert_class=row.ncert_class,
                chapter=row.ncert_chapter_legacy,
                chapter_title=row.ncert_chapter_title_legacy,
                topic=row.topic,
            )
            if row.ncert_chapter_legacy is not None
            else None,
            display_label=row.display_label,
        )
        for row in rows
    ]


async def get_problem(session: AsyncSession, problem_id: str) -> Problem | None:
    row = await session.get(ProblemModel, problem_id)
    if row is None:
        return None
    return Problem(
        problem_id=row.id,
        ncert_ref=NcertRef(
            ncert_class=row.ncert_class,
            chapter=row.ncert_chapter,
            chapter_title=row.ncert_chapter_title,
            topic=row.topic,
        ),
        ncert_ref_legacy=NcertRef(
            ncert_class=row.ncert_class,
            chapter=row.ncert_chapter_legacy,
            chapter_title=row.ncert_chapter_title_legacy,
            topic=row.topic,
        )
        if row.ncert_chapter_legacy is not None
        else None,
        display_label=row.display_label,
        given=row.given,
        final_answer=row.final_answer,
        step_graph=[StepNode.model_validate(node) for node in row.step_graph],
        alt_paths=[AltPath.model_validate(path) for path in (row.alt_paths or [])],
    )
