from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_ingestion_service, get_ws_manager
from app.core.websocket_manager import ConnectionManager
from app.schemas.patient_request_item import BatchIngestRequest, BatchIngestResponse
from app.services.ingestion_service import IngestionService

router = APIRouter(tags=["Ingestion"])


@router.post(
    "/ingest",
    response_model=BatchIngestResponse,
    status_code=status.HTTP_200_OK,
    summary="Ingest a batch of patient request items",
    description=(
        "Accepts a list of patient request items from the external clinic system. "
        "Items are upserted by ID and automatically grouped into patient requests."
    ),
)
async def ingest_batch(
    payload: BatchIngestRequest,
    service: IngestionService = Depends(get_ingestion_service),
    ws_manager: ConnectionManager = Depends(get_ws_manager),
) -> BatchIngestResponse:
    result = service.ingest_batch(payload.items)
    await ws_manager.broadcast({"type": "refresh"})
    return result
