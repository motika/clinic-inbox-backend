"""IngestionService — processes batches of patient request items.

Responsibilities:
  - Assign a UUID when the caller omits an item ID.
  - Route each item to create or update logic.
  - Own the transaction boundary (commit / rollback).
  - Delegate grouping decisions to RequestAggregationService.
  - Delegate persistence to the repository layer.
"""
import json
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.domain.models import PatientRequestItem
from app.repositories.patient_request_item_repository import PatientRequestItemRepository
from app.repositories.patient_request_repository import PatientRequestRepository
from app.schemas.patient_request_item import BatchIngestResponse, PatientRequestItemInput
from app.services.request_aggregation_service import RequestAggregationService

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(
        self,
        db: Session,
        item_repo: PatientRequestItemRepository,
        request_repo: PatientRequestRepository,
        aggregation_service: RequestAggregationService,
    ) -> None:
        self._db = db
        self._item_repo = item_repo
        self._request_repo = request_repo
        self._agg = aggregation_service

    def ingest_batch(self, inputs: list[PatientRequestItemInput]) -> BatchIngestResponse:
        """Process a list of item inputs within a single transaction."""
        try:
            for item_input in inputs:
                self._process_item(item_input)
            self._db.commit()
        except Exception:
            self._db.rollback()
            logger.exception("Batch ingestion failed — transaction rolled back.")
            raise

        logger.info("Ingested batch of %d item(s).", len(inputs))
        return BatchIngestResponse(processed=len(inputs))

    def _process_item(self, inp: PatientRequestItemInput) -> None:
        item_id = inp.id or str(uuid.uuid4())
        existing = self._item_repo.get_by_id(item_id)

        if existing is None:
            self._create_item(item_id, inp)
        else:
            self._update_item(existing, inp)

    def _create_item(self, item_id: str, inp: PatientRequestItemInput) -> None:
        request = self._agg.get_or_create_request(inp.patient_id, inp.department)
        item = PatientRequestItem(
            id=item_id,
            patient_id=inp.patient_id,
            department=inp.department,
            status=inp.status,
            message_text=inp.message_text,
            medications=json.dumps(inp.medications) if inp.medications else None,
            request_id=request.id,
        )
        self._item_repo.add(item)
        self._touch_request(request.id)
        logger.debug("Created item %r → request %r", item_id, request.id)

        if inp.status == "Closed":
            self._agg.maybe_close_request(request.id)

    def _update_item(self, item: PatientRequestItem, inp: PatientRequestItemInput) -> None:
        if item.department != inp.department:
            self._handle_department_reassignment(item, inp.patient_id, inp.department)

        item.message_text = inp.message_text
        item.medications = json.dumps(inp.medications) if inp.medications else None
        item.status = inp.status
        item.updated_at = datetime.now(timezone.utc)
        self._item_repo.flush()

        if item.request_id:
            self._touch_request(item.request_id)
            self._agg.maybe_close_request(item.request_id)

    def _handle_department_reassignment(
        self, item: PatientRequestItem, patient_id: str, new_department: str
    ) -> None:
        old_request_id = item.request_id
        logger.info("Reassigning item %r: %r → %r", item.id, item.department, new_department)

        item.department = new_department
        item.request_id = None
        self._item_repo.flush()

        if old_request_id:
            self._touch_request(old_request_id)
            self._agg.maybe_close_request(old_request_id)

        new_request = self._agg.get_or_create_request(patient_id, new_department)
        item.request_id = new_request.id
        self._item_repo.flush()

    def _touch_request(self, request_id: str) -> None:
        """Bump the parent request's updated_at so the dashboard reflects the change."""
        request = self._request_repo.get_by_id(request_id)
        if request:
            request.updated_at = datetime.now(timezone.utc)
            self._item_repo.flush()
