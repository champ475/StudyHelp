"""Classes 6–12 engine path end-to-end against real Postgres + Redis
(ARCHITECTURE.md D91–D93): MathJSON in, engine verdict, malrule
classification, gated dialogue, grade-aware persona, curriculum registry,
and the DPDP-gated student model."""

import json
import uuid
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from studyhelp import config
from studyhelp.content.builders import fields, node, problem
from studyhelp.db.models import (
    Chapter,
    CurriculumEdition,
    ProblemModel,
    Skill,
    SkillChapter,
    StudentSkillMastery,
    User,
    UserRole,
)
from studyhelp.main import app
from studyhelp.seed.loader import upsert_problems

PROBLEM_ID = "it-engine-linear-001"
ENGINE_PROBLEM = problem(
    PROBLEM_ID,
    [
        node("s1", "equation", "2x = 4", ["s2"]),
        node("s2", "equation", "x = 2", [], ["solved_for:x"]),
    ],
    {"expr": "x = 2"},
    start="2x + 3 = 7",
    topic="c07.it_simple_equations",
    display_label="Solve 2x + 3 = 7",
)


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    await upsert_problems(db_session, [ENGINE_PROBLEM])
    await db_session.commit()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    # Retire (never delete: events reference it) so a dev DB's catalog
    # doesn't show the test problem.
    await db_session.execute(
        update(ProblemModel).where(ProblemModel.id == PROBLEM_ID).values(is_active=False)
    )
    await db_session.commit()


def _events(raw: str) -> dict[str, list[dict[str, object]]]:
    out: dict[str, list[dict[str, object]]] = {}
    for block in raw.strip().split("\n\n"):
        lines = block.splitlines()
        name = next(line[7:] for line in lines if line.startswith("event: "))
        data = json.loads(next(line[6:] for line in lines if line.startswith("data: ")))
        out.setdefault(name, []).append(data)
    return out


async def _session(client: AsyncClient, grade: int | None = 7) -> str:
    body = {"display_name": "engine-tester"}
    if grade is not None:
        body["grade"] = grade  # type: ignore[assignment]
    response = await client.post("/sessions", json=body)
    assert response.status_code == 200
    return str(response.json()["session_id"])


async def _submit(
    client: AsyncClient,
    session_id: str,
    text: str,
    accepted: list[str] | None = None,
    previous: str | None = None,
) -> dict[str, list[dict[str, object]]]:
    response = await client.post(
        f"/sessions/{session_id}/steps",
        json={
            "problem_id": PROBLEM_ID,
            "accepted_step_ids": accepted or [],
            "student_step": {"step_type": "math_line", "fields": fields(text)},
            "timing_policy": "immediate",
            "previous_line": fields(previous) if previous else None,
        },
    )
    assert response.status_code == 200
    return _events(response.text)


async def test_retired_problem_leaves_the_catalog(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await db_session.execute(
        update(ProblemModel).where(ProblemModel.id == PROBLEM_ID).values(is_active=False)
    )
    await db_session.commit()
    ids = {p["problem_id"] for p in (await client.get("/problems")).json()}
    assert PROBLEM_ID not in ids
    await db_session.execute(
        update(ProblemModel).where(ProblemModel.id == PROBLEM_ID).values(is_active=True)
    )
    await db_session.commit()
    ids = {p["problem_id"] for p in (await client.get("/problems")).json()}
    assert PROBLEM_ID in ids


async def test_public_engine_problem_offers_the_math_editor(client: AsyncClient) -> None:
    body = (await client.get(f"/problems/{PROBLEM_ID}")).json()
    assert body["given"] == {"start": "2x + 3 = 7"}
    assert {n["input_mode"] for n in body["step_graph"]} == {"math"}
    assert "x = 2" not in json.dumps(body["step_graph"])


async def test_wrong_line_is_classified_by_malrule_and_gets_a_dialogue_turn(
    client: AsyncClient,
) -> None:
    session_id = await _session(client)
    events = await _submit(client, session_id, "2x = 10")
    verdict = events["verdict"][0]
    assert verdict["is_valid"] is False
    classification = events["classification"][0]
    assert classification["source"] == "rule"
    assert classification["bug_code"] == "ALG1-transpose-no-sign-change"
    turn = events["turn_complete"][0]
    assert turn["dialogue_event"] == "explaining"
    assert turn["message"]
    detail = turn["pipeline_confidence_detail"]
    assert isinstance(detail, dict)
    # Class 7 uses the engine's own calibrator (D109), never Class 5's.
    assert detail["verify"]["calibrated"] is True
    assert detail["verify"]["signal"].startswith(("band=middle|", "tier="))


async def test_milestone_skip_ahead_and_intermediate_lines(client: AsyncClient) -> None:
    session_id = await _session(client)
    first = (await _submit(client, session_id, "4 = 2x"))["verdict"][0]
    assert first["is_valid"] and first["matched_step_id"] == "s1"

    skip = (await _submit(client, session_id, "x = 2"))["verdict"][0]
    assert skip["is_valid"] and skip["matched_step_id"] == "s2"

    middle = (await _submit(client, session_id, "4x + 6 = 14"))["verdict"][0]
    assert middle["is_valid"] and middle["matched_step_id"] is None
    assert middle["error_signal"]["note"] == "valid_intermediate_line"

    after = await _submit(client, session_id, "x = 4/2", accepted=["s1"], previous="2x = 4")
    assert after["verdict"][0]["matched_step_id"] == "s2"


async def test_free_text_is_rejected_for_a_math_node(client: AsyncClient) -> None:
    session_id = await _session(client)
    response = await client.post(
        f"/sessions/{session_id}/steps",
        json={
            "problem_id": PROBLEM_ID,
            "student_step": {"step_type": "math_line", "fields": {"text": "2x = 4"}},
        },
    )
    verdict = _events(response.text)["verdict"][0]
    assert verdict["is_valid"] is False
    assert verdict["error_signal"]["kind"] == "malformed"


async def test_curriculum_registry_is_seeded(db_session: AsyncSession) -> None:
    edition = await db_session.get(CurriculumEdition, "ncert.c05.maths_mela.2025")
    assert edition is not None and edition.ncert_class == 5
    chapters = await db_session.scalar(
        select(func.count()).select_from(Chapter).where(Chapter.edition_id == edition.id)
    )
    assert chapters == 15
    measurement_chapters = await db_session.scalar(
        select(func.count())
        .select_from(SkillChapter)
        .where(SkillChapter.skill_id == "c05.measurement")
    )
    assert measurement_chapters == 3
    assert await db_session.get(Skill, "c05.fractions_addition") is not None


async def test_user_grade_is_range_checked(db_session: AsyncSession) -> None:
    db_session.add(User(id=uuid.uuid4(), role=UserRole.STUDENT, display_name="x", grade=13))
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


async def test_student_model_is_off_by_default_and_records_when_enabled(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Class 5 problem so the skill exists in the seeded registry.
    async def attempts(user_id: str) -> int:
        value = await db_session.scalar(
            select(func.coalesce(func.sum(StudentSkillMastery.attempts), 0)).where(
                StudentSkillMastery.user_id == uuid.UUID(user_id)
            )
        )
        return int(value or 0)

    async def submit_class5(session_id: str) -> None:
        await client.post(
            f"/sessions/{session_id}/steps",
            json={
                "problem_id": "fractions-add-001",
                "student_step": {"step_type": "free_text_step", "fields": {"text": "3/12 + 2/12"}},
            },
        )

    off = await client.post("/sessions", json={"display_name": "off", "grade": 5})
    await submit_class5(off.json()["session_id"])
    assert await attempts(off.json()["user_id"]) == 0

    monkeypatch.setenv("STUDENT_MODEL_ENABLED", "true")
    config.get_settings.cache_clear()
    on = await client.post("/sessions", json={"display_name": "on", "grade": 5})
    await submit_class5(on.json()["session_id"])
    db_session.expire_all()
    assert await attempts(on.json()["user_id"]) == 1
