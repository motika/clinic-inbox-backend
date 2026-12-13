"""Repository for PatientRequestItem persistence operations."""
import logging

from sqlalchemy.orm import Session

from app.domain.models import PatientRequestItem

logger = logging.getLogger(__name__)


class PatientRequestItemRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    # ── reads ────────────────────────────────────────────────

    def get_by_id(self, item_id: str) -> PatientRequestItem | None:
        return self._db.get(PatientRequestItem, item_id)

    def count_open_items_for_request(self, request_id: str) -> int:
        return (
            self._db.query(PatientRequestItem)
            .filter(
                PatientRequestItem.request_id == request_id,
                PatientRequestItem.status == "Open",
            )
            .count()
        )

    # ── writes ───────────────────────────────────────────────

    def add(self, item: PatientRequestItem) -> PatientRequestItem:
        self._db.add(item)
        self._db.flush()
        logger.debug("Created patient request item %r", item.id)
        return item

    def flush(self) -> None:
        """Flush pending changes within the current transaction."""
        self._db.flush()
