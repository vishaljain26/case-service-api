import pytest

@pytest.mark.asyncio
async def test_create_and_get_case(client):
    payload = {
        "reference_number": "TX-2026-001",
        "payload": {"amount": 150, "type": "traffic_violation"},
    }
    r = await client.post("/cases", json=payload)
    assert r.status_code == 201
    data = r.json()
    assert "id" in data
    assert data["reference_number"] == "TX-2026-001"
    assert data["status"].upper() == "PENDING"

    case_id = data["id"]
    r2 = await client.get(f"/cases/{case_id}")
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2["id"] == case_id
    assert data2["reference_number"] == "TX-2026-001"

@pytest.mark.asyncio
async def test_invalid_create_returns_422(client):
    # reference_number invalid (empty) -> violates Field(min_length=1)
    payload = {"reference_number": "", "payload": {"x": 1}}
    r = await client.post("/cases", json=payload)
    assert r.status_code == 422

@pytest.mark.asyncio
async def test_process_changes_status_to_completed(client):
    # create
    payload = {"reference_number": "TX-2026-002", "payload": {"x": 1}}
    r = await client.post("/cases", json=payload)
    case_id = r.json()["id"]

    # process (Celery eager -> runs immediately)
    rp = await client.post(f"/cases/{case_id}/process")
    assert rp.status_code == 200
    assert rp.json()["queued"] is True

    # fetch
    r2 = await client.get(f"/cases/{case_id}")
    assert r2.status_code == 200
    assert r2.json()["status"].upper() == "COMPLETED"

@pytest.mark.asyncio
async def test_process_twice_is_invalid_transition(client):
    payload = {"reference_number": "TX-2026-003", "payload": {"x": 1}}
    r = await client.post("/cases", json=payload)
    case_id = r.json()["id"]

    rp1 = await client.post(f"/cases/{case_id}/process")
    assert rp1.status_code == 200

    # second attempt should conflict (case no longer PENDING)
    rp2 = await client.post(f"/cases/{case_id}/process")
    assert rp2.status_code == 409
