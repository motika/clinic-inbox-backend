from typing import Optional

from pydantic import BaseModel, Field

from app.domain.enums import Department, ItemStatus


class PatientRequestItemInput(BaseModel):
    """Payload for a single item inside a batch ingest request."""

    id: Optional[str] = Field(
        default=None,
        description="External item ID from the source system. Auto-generated if omitted.",
    )
    patient_id: str
    department: Department
    status: ItemStatus = ItemStatus.OPEN
    message_text: Optional[str] = None
    medications: Optional[list[str]] = None


class BatchIngestRequest(BaseModel):
    items: list[PatientRequestItemInput] = Field(..., min_length=1)


class BatchIngestResponse(BaseModel):
    processed: int


class PatientRequestItemOut(BaseModel):
    id: str
    patient_id: str
    message_text: Optional[str]
    medications: Optional[list[str]]
    department: Department
    status: ItemStatus

    model_config = {"from_attributes": True}
