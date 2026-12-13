"""RequestQueryService — read-only queries for patient requests.

Kept separate from the write path so it can later be scaled independently
(e.g. pointed at a read replica) without touching ingestion logic.
"""
import logging

from app.domain.exceptions import RequestNotFoundError
from app.domain.models import PatientRequest
from app.repositories.patient_request_repository import PatientRequestRepository

logger = logging.getLogger(__name__)


class RequestQueryService:
    def __init__(self, request_repo: PatientRequestRepository) -> None:
        self._request_repo = request_repo

    def list_requests(
        self,
        *,
        department: str | None = None,
        status: str = "Open",
    ) -> list[PatientRequest]:
        return self._request_repo.list(department=department, status=status)

    def get_request(self, request_id: str) -> PatientRequest:
        request = self._request_repo.get_by_id(request_id)
        if request is None:
            raise RequestNotFoundError(request_id)
        return request
