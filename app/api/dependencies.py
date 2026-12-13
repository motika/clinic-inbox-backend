"""FastAPI dependency providers."""
from collections.abc import Generator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.websocket_manager import ConnectionManager, manager
from app.repositories.patient_request_item_repository import PatientRequestItemRepository
from app.repositories.patient_request_repository import PatientRequestRepository
from app.services.ingestion_service import IngestionService
from app.services.request_aggregation_service import RequestAggregationService
from app.services.request_query_service import RequestQueryService


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_item_repo(db: Session = Depends(get_db)) -> PatientRequestItemRepository:
    return PatientRequestItemRepository(db)


def get_request_repo(db: Session = Depends(get_db)) -> PatientRequestRepository:
    return PatientRequestRepository(db)


def get_aggregation_service(
    request_repo: PatientRequestRepository = Depends(get_request_repo),
    item_repo: PatientRequestItemRepository = Depends(get_item_repo),
) -> RequestAggregationService:
    return RequestAggregationService(request_repo, item_repo)


def get_ingestion_service(
    db: Session = Depends(get_db),
    item_repo: PatientRequestItemRepository = Depends(get_item_repo),
    request_repo: PatientRequestRepository = Depends(get_request_repo),
    agg: RequestAggregationService = Depends(get_aggregation_service),
) -> IngestionService:
    return IngestionService(db, item_repo, request_repo, agg)


def get_query_service(
    request_repo: PatientRequestRepository = Depends(get_request_repo),
) -> RequestQueryService:
    return RequestQueryService(request_repo)


def get_ws_manager() -> ConnectionManager:
    return manager
