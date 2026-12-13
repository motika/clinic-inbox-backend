"""Repository for PatientRequest persistence operations."""
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.domain.models import PatientRequest

logger = logging.getLogger(__name__)


class PatientRequestRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    # ── reads ────────────────────────────────────────────────

    def get_by_id(self, request_id: str) -> PatientRequest | None:
        return self._db.get(PatientRequest, request_id)

    def get_open_by_patient_and_dept(
        self, patient_id: str, department: str
    ) -> PatientRequest | None:
        return (
            self._db.query(PatientRequest)
            .filter(
                PatientRequest.patient_id == patient_id,
                PatientRequest.department == department,
                PatientRequest.status == "Open",
            )
            .first()
        )

    def list(
        self,
        *,
        department: str | None = None,
        status: str | None = "Open",
    ) -> list[PatientRequest]:
        q = self._db.query(PatientRequest)
        if department:
            q = q.filter(PatientRequest.department == department)
        if status:
            q = q.filter(PatientRequest.status == status)
        return q.order_by(PatientRequest.patient_id.asc()).all()

    # ── writes ───────────────────────────────────────────────

    def add(self, request: PatientRequest) -> PatientRequest:
        self._db.add(request)
        self._db.flush()
        logger.debug("Created patient request %r", request.id)
        return request

    def close(self, request: PatientRequest) -> None:
        request.status = "Closed"
        request.updated_at = datetime.now(timezone.utc)
        self._db.flush()
        logger.info("Closed patient request %r", request.id)
