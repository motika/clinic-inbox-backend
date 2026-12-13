"""Tests — grouping: items are consolidated into one request per (patient, dept)."""
from app.domain.models import PatientRequestItem
from app.schemas.patient_request_item import PatientRequestItemInput
from app.services.ingestion_service import IngestionService
from tests.conftest import make_input


def ingest(service: IngestionService, *items: dict) -> None:
    service.ingest_batch([PatientRequestItemInput(**i) for i in items])


def test_first_item_creates_a_request(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1"))
    requests = request_repo.list()
    assert len(requests) == 1
    assert requests[0].patient_id == "P001"
    assert requests[0].department == "Dermatology"
    assert requests[0].status == "Open"


def test_two_items_same_patient_and_dept_share_one_request(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1"), make_input(id="i2"))
    assert len(request_repo.list()) == 1


def test_same_patient_different_depts_get_separate_requests(ingestion_service, request_repo):
    ingest(
        ingestion_service,
        make_input(id="i1", department="Dermatology"),
        make_input(id="i2", department="Radiology"),
    )
    assert len(request_repo.list(status=None)) == 2


def test_different_patients_same_dept_get_separate_requests(ingestion_service, request_repo):
    ingest(
        ingestion_service,
        make_input(id="i1", patient_id="P001"),
        make_input(id="i2", patient_id="P002"),
    )
    assert len(request_repo.list(status=None)) == 2


def test_re_ingesting_same_item_is_idempotent(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1", message_text="Original"))
    ingest(ingestion_service, make_input(id="i1", message_text="Original"))
    assert len(request_repo.list()) == 1


def test_message_update_reflected_on_item(ingestion_service, item_repo):
    ingest(ingestion_service, make_input(id="i1", message_text="Original"))
    ingest(ingestion_service, make_input(id="i1", message_text="Updated"))
    assert item_repo.get_by_id("i1").message_text == "Updated"


def test_medications_update_reflected_on_item(ingestion_service, item_repo):
    import json
    ingest(ingestion_service, make_input(id="i1", medications=["aspirin"]))
    ingest(ingestion_service, make_input(id="i1", medications=["aspirin", "ibuprofen"]))
    assert json.loads(item_repo.get_by_id("i1").medications) == ["aspirin", "ibuprofen"]


def test_item_without_id_gets_auto_generated_uuid(ingestion_service, db):
    ingest(ingestion_service, make_input())
    items = db.query(PatientRequestItem).all()
    assert len(items) == 1
    assert len(items[0].id) == 36
