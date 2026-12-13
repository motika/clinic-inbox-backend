from datetime import datetime

from pydantic import BaseModel

from app.domain.enums import Department, RequestStatus
from app.schemas.patient_request_item import PatientRequestItemOut


class PatientRequestOut(BaseModel):
    id: str
    patient_id: str
    department: Department
    status: RequestStatus
    created_at: datetime
    updated_at: datetime
    items: list[PatientRequestItemOut]

    model_config = {"from_attributes": True}
