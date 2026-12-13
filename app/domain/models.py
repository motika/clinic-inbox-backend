"""SQLAlchemy ORM models.

Using SQLAlchemy 2.x mapped_column / Mapped style for full type-safety.
datetime fields use timezone-aware UTC to avoid the deprecated utcnow().
"""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_uuid() -> str:
    return str(uuid.uuid4())


class PatientRequest(Base):
    """
    Consolidated view of all items for a (patient, department) pair.

    Invariant: at most one Open request per (patient_id, department).
    Closed requests are preserved for audit / medical history.
    """

    __tablename__ = "patient_requests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_new_uuid)
    patient_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    department: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="Open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    items: Mapped[list["PatientRequestItem"]] = relationship(
        "PatientRequestItem", back_populates="request", lazy="select"
    )

    def __repr__(self) -> str:
        return (
            f"<PatientRequest id={self.id!r} patient={self.patient_id!r} "
            f"dept={self.department!r} status={self.status!r}>"
        )


class PatientRequestItem(Base):
    """
    A single message / medication-refill submitted by a patient.

    The external ID (from the source system) is used as the primary key so
    re-ingesting the same item is idempotent.
    """

    __tablename__ = "patient_request_items"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String, nullable=False)
    message_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    medications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON list[str]
    department: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="Open")
    request_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("patient_requests.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    request: Mapped[Optional["PatientRequest"]] = relationship(
        "PatientRequest", back_populates="items"
    )

    def __repr__(self) -> str:
        return (
            f"<PatientRequestItem id={self.id!r} patient={self.patient_id!r} "
            f"dept={self.department!r} status={self.status!r}>"
        )
