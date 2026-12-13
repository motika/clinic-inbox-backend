import json

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_query_service
from app.domain.enums import Department, RequestStatus
from app.domain.exceptions import RequestNotFoundError
from app.domain.models import PatientRequest
from app.schemas.patient_request import PatientRequestOut
from app.schemas.patient_request_item import PatientRequestItemOut
from app.services.request_query_service import RequestQueryService

router = APIRouter(tags=["Requests"])


@router.get("/requests", response_model=list[PatientRequestOut], summary="List patient requests")
def list_requests(
    department: Department | None = Query(default=None),
    status: RequestStatus = Query(default=RequestStatus.OPEN),
    service: RequestQueryService = Depends(get_query_service),
) -> list[PatientRequestOut]:
    requests = service.list_requests(
        department=department.value if department else None,
        status=status.value,
    )
    return [_serialize(r) for r in requests]


@router.get("/requests/{request_id}", response_model=PatientRequestOut, summary="Get a single patient request")
def get_request(
    request_id: str,
    service: RequestQueryService = Depends(get_query_service),
) -> PatientRequestOut:
    try:
        request = service.get_request(request_id)
    except RequestNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return _serialize(request)


def _serialize(request: PatientRequest) -> PatientRequestOut:
    items_out = []
    for item in sorted(request.items, key=lambda i: i.updated_at, reverse=True):
        meds = None
        if item.medications:
            try:
                meds = json.loads(item.medications)
            except (ValueError, TypeError):
                meds = None
        items_out.append(
            PatientRequestItemOut(
                id=item.id,
                patient_id=item.patient_id,
                message_text=item.message_text,
                medications=meds,
                department=item.department,
                status=item.status,
            )
        )
    return PatientRequestOut(
        id=request.id,
        patient_id=request.patient_id,
        department=request.department,
        status=request.status,
        created_at=request.created_at,
        updated_at=request.updated_at,
        items=items_out,
    )
