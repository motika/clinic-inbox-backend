"""Tests — API layer: HTTP contracts via FastAPI TestClient."""
from fastapi.testclient import TestClient

INGEST_URL   = "/api/v1/ingest"
REQUESTS_URL = "/api/v1/requests"


def _ingest(client: TestClient, *items: dict) -> None:
    resp = client.post(INGEST_URL, json={"items": list(items)})
    assert resp.status_code == 200
    assert resp.json()["processed"] == len(items)


def test_ingest_returns_processed_count(client):
    resp = client.post(INGEST_URL, json={"items": [
        {"patient_id": "P1", "department": "Dermatology", "status": "Open", "message_text": "Hi"},
    ]})
    assert resp.status_code == 200
    assert resp.json() == {"processed": 1}


def test_ingest_empty_batch_rejected(client):
    resp = client.post(INGEST_URL, json={"items": []})
    assert resp.status_code == 422


def test_ingest_invalid_department_rejected(client):
    resp = client.post(INGEST_URL, json={"items": [
        {"patient_id": "P1", "department": "Dentistry", "status": "Open"},
    ]})
    assert resp.status_code == 422


def test_ingest_auto_generates_item_id(client):
    resp = client.post(INGEST_URL, json={"items": [
        {"patient_id": "P1", "department": "Primary", "status": "Open"},
    ]})
    assert resp.status_code == 200


def test_list_requests_returns_open_by_default(client):
    _ingest(client, {"patient_id": "P1", "department": "Dermatology", "status": "Open", "message_text": "A"})
    resp = client.get(REQUESTS_URL, params={"department": "Dermatology"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["patient_id"] == "P1"
    assert data[0]["status"] == "Open"


def test_list_requests_filters_by_department(client):
    _ingest(client,
        {"patient_id": "P1", "department": "Dermatology", "status": "Open"},
        {"patient_id": "P2", "department": "Radiology",   "status": "Open"},
    )
    resp = client.get(REQUESTS_URL, params={"department": "Dermatology"})
    assert all(r["department"] == "Dermatology" for r in resp.json())


def test_list_requests_items_contain_medications(client):
    _ingest(client, {"patient_id": "P1", "department": "Primary", "status": "Open",
                     "medications": ["aspirin", "ibuprofen"]})
    resp = client.get(REQUESTS_URL, params={"department": "Primary"})
    meds = resp.json()[0]["items"][0]["medications"]
    assert meds == ["aspirin", "ibuprofen"]


def test_list_closed_requests(client):
    _ingest(client, {"id": "x1", "patient_id": "P1", "department": "Primary", "status": "Open"})
    _ingest(client, {"id": "x1", "patient_id": "P1", "department": "Primary", "status": "Closed"})
    resp = client.get(REQUESTS_URL, params={"department": "Primary", "status": "Closed"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_get_request_by_id(client):
    _ingest(client, {"patient_id": "P1", "department": "Radiology", "status": "Open", "message_text": "Scan"})
    request_id = client.get(REQUESTS_URL, params={"department": "Radiology"}).json()[0]["id"]
    resp = client.get(f"{REQUESTS_URL}/{request_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == request_id


def test_get_request_not_found_returns_404(client):
    resp = client.get(f"{REQUESTS_URL}/nonexistent-uuid")
    assert resp.status_code == 404
