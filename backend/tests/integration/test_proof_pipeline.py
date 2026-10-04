"""Structured two-column proofs end-to-end against real Postgres + Redis
(ARCHITECTURE.md D102): the seeded Class 9 proof is served with the proof
input and its closed reason list, a wrong reason is rejected and
classified deterministically, and a right line advances."""

import json

from httpx import ASGITransport, AsyncClient

from studyhelp.content.builders import proof_line
from studyhelp.main import app

PROBLEM_ID = "c09.quadrilateral_proofs-001"  # △ABC ≅ △CDA in parallelogram ABCD


def _events(raw: str) -> dict[str, list[dict[str, object]]]:
    out: dict[str, list[dict[str, object]]] = {}
    for block in raw.strip().split("\n\n"):
        lines = block.splitlines()
        name = next(line[7:] for line in lines if line.startswith("event: "))
        data = json.loads(next(line[6:] for line in lines if line.startswith("data: ")))
        out.setdefault(name, []).append(data)
    return out


async def _submit(
    client: AsyncClient, session_id: str, statement: str, reason: str, accepted: list[str]
) -> dict[str, list[dict[str, object]]]:
    step = proof_line(statement, reason)
    response = await client.post(
        f"/sessions/{session_id}/steps",
        json={
            "problem_id": PROBLEM_ID,
            "accepted_step_ids": accepted,
            "student_step": step.model_dump(),
            "timing_policy": "immediate",
        },
    )
    assert response.status_code == 200
    return _events(response.text)


async def test_proof_problem_is_served_with_the_proof_input() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        body = (await client.get(f"/problems/{PROBLEM_ID}")).json()
    assert {n["input_mode"] for n in body["step_graph"]} == {"proof"}
    assert "ASA" in body["given"]["reasons"]
    assert body["given"]["facts"] == ["AB ∥ DC", "AD ∥ BC"]
    assert body["given"]["diagram_spec"]["type"] == "figure"
    assert "∠BAC" not in json.dumps(body["step_graph"], ensure_ascii=False)


async def test_wrong_reason_is_classified_without_the_llm_and_a_right_line_advances() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/sessions", json={"display_name": "proof-tester", "grade": 9})
        session_id = str(response.json()["session_id"])

        wrong = await _submit(client, session_id, "∠BAC = ∠DCA", "Corresponding angles", [])
        verdict = wrong["verdict"][0]
        assert verdict["is_valid"] is False
        assert verdict["error_signal"]["note"] == "proof:wrong_reason"  # type: ignore[index]
        classification = wrong["classification"][0]
        assert classification["source"] == "rule"
        assert classification["misconception_id"] == "c09.quadrilateral_proofs.wrong_reason"
        message = str(wrong["turn_complete"][0]["message"] or "")
        assert "Alternate angles" not in message  # the reason is protected

        right = await _submit(client, session_id, "∠DCA = ∠BAC", "Alternate angles", [])
        assert right["verdict"][0]["is_valid"] is True
        assert right["verdict"][0]["matched_step_id"] == "s1"


async def test_problems_with_structured_given_values_open() -> None:
    """Regression (D103): `_public_given` hashed every `given` value, so a
    list or dict — a proof's reasons, a Class 6 bar chart's
    `diagram_spec` — raised and the problem couldn't be opened."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/problems/c06.data_handling-001")
    assert response.status_code == 200
    assert response.json()["given"]["diagram_spec"]["type"] == "bar_chart"
