"""Tests — closing: requests close when all items close."""
from app.schemas.patient_request_item import PatientRequestItemInput
from app.services.ingestion_service import IngestionService
from tests.conftest import make_input


def ingest(service: IngestionService, *items: dict) -> None:
    service.ingest_batch([PatientRequestItemInput(**i) for i in items])


def test_closing_item_preserves_message(ingestion_service, item_repo):
    ingest(ingestion_service, make_input(id="i1", message_text="Rash", medications=["aspirin"]))
    ingest(ingestion_service, make_input(id="i1", status="Closed", message_text="Rash"))
    item = item_repo.get_by_id("i1")
    assert item.status == "Closed"
    assert item.message_text == "Rash"


def test_single_item_closed_closes_request(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1"))
    ingest(ingestion_service, make_input(id="i1", status="Closed"))
    assert request_repo.list(status=None)[0].status == "Closed"


def test_all_items_closed_closes_request(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1"), make_input(id="i2"))
    ingest(
        ingestion_service,
        make_input(id="i1", status="Closed"),
        make_input(id="i2", status="Closed"),
    )
    assert request_repo.list(status=None)[0].status == "Closed"


def test_partial_close_keeps_request_open(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1"), make_input(id="i2"))
    ingest(ingestion_service, make_input(id="i1", status="Closed"))
    assert request_repo.list()[0].status == "Open"


def test_closed_request_is_preserved_for_audit(ingestion_service, request_repo):
    ingest(ingestion_service, make_input(id="i1"))
    ingest(ingestion_service, make_input(id="i1", status="Closed"))
    all_requests = request_repo.list(status=None)
    assert len(all_requests) == 1
    assert all_requests[0].status == "Closed"


def test_new_item_for_same_patient_dept_after_close_creates_fresh_request(
    ingestion_service, request_repo
):
    ingest(ingestion_service, make_input(id="i1"))
    ingest(ingestion_service, make_input(id="i1", status="Closed"))
    ingest(ingestion_service, make_input(id="i2"))
    open_requests = request_repo.list(status="Open")
    assert len(open_requests) == 1
    assert open_requests[0].items[0].id == "i2"
