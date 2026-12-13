"""Tests — department reassignment."""
from app.schemas.patient_request_item import PatientRequestItemInput
from app.services.ingestion_service import IngestionService
from tests.conftest import make_input


def ingest(service: IngestionService, *items: dict) -> None:
    service.ingest_batch([PatientRequestItemInput(**i) for i in items])


def test_reassigned_item_moves_to_new_department(ingestion_service, item_repo):
    ingest(ingestion_service, make_input(id="i1", department="Dermatology"))
    ingest(ingestion_service, make_input(id="i1", department="Radiology"))
    assert item_repo.get_by_id("i1").department == "Radiology"


def test_reassigned_item_is_attached_to_new_request(ingestion_service, item_repo, request_repo):
    ingest(ingestion_service, make_input(id="i1", department="Dermatology"))
    ingest(ingestion_service, make_input(id="i1", department="Radiology"))
    new_request = request_repo.get_open_by_patient_and_dept("P001", "Radiology")
    assert new_request is not None
    assert item_repo.get_by_id("i1").request_id == new_request.id


def test_old_request_closed_when_last_item_reassigned(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1", department="Dermatology"))
    ingest(ingestion_service, make_input(id="i1", department="Radiology"))
    old_request = request_repo.list(department="Dermatology", status=None)
    assert len(old_request) == 1
    assert old_request[0].status == "Closed"


def test_old_request_stays_open_when_other_items_remain(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1"), make_input(id="i2"))
    ingest(ingestion_service, make_input(id="i1", department="Radiology"))
    derm_request = request_repo.get_open_by_patient_and_dept("P001", "Dermatology")
    assert derm_request is not None
    assert derm_request.status == "Open"


def test_reassignment_to_existing_open_request_reuses_it(ingestion_service, request_repo):
    ingest(
        ingestion_service,
        make_input(id="i1", department="Dermatology"),
        make_input(id="i2", department="Radiology"),
    )
    ingest(ingestion_service, make_input(id="i1", department="Radiology"))
    radiology_requests = request_repo.list(department="Radiology", status="Open")
    assert len(radiology_requests) == 1


def test_total_request_count_after_reassignment(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1", department="Dermatology"))
    ingest(ingestion_service, make_input(id="i1", department="Radiology"))
    assert len(request_repo.list(status=None)) == 2
