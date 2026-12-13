"""RequestAggregationService — enforces the core grouping invariant.

Invariant: at most one Open PatientRequest per (patient_id, department) pair.

This service is the authoritative place for:
  - Finding or creating an open request.
  - Closing a request once no open items remain.
"""
import logging

from app.domain.models import PatientRequest
from app.repositories.patient_request_item_repository import PatientRequestItemRepository
from app.repositories.patient_request_repository import PatientRequestRepository

logger = logging.getLogger(__name__)


class RequestAggregationService:
    def __init__(
        self,
        request_repo: PatientRequestRepository,
        item_repo: PatientRequestItemRepository,
    ) -> None:
        self._request_repo = request_repo
        self._item_repo = item_repo

    def get_or_create_request(self, patient_id: str, department: str) -> PatientRequest:
        """Return the open request for (patient, dept), creating one if absent."""
        request = self._request_repo.get_open_by_patient_and_dept(patient_id, department)
        if request is None:
            request = self._request_repo.add(
                PatientRequest(patient_id=patient_id, department=department)
            )
            logger.debug(
                "New request %r — patient=%r dept=%r", request.id, patient_id, department
            )
        return request

    def maybe_close_request(self, request_id: str) -> None:
        """Close the request if zero open items remain."""
        request = self._request_repo.get_by_id(request_id)
        if request is None or request.status != "Open":
            return

        open_count = self._item_repo.count_open_items_for_request(request_id)
        if open_count == 0:
            self._request_repo.close(request)
