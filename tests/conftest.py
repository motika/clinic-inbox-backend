"""Shared pytest fixtures."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.domain.models  # noqa: F401 — register models with Base.metadata
from app.api.dependencies import get_db
from app.core.database import Base
from app.main import create_app
from app.repositories.patient_request_item_repository import PatientRequestItemRepository
from app.repositories.patient_request_repository import PatientRequestRepository
from app.services.ingestion_service import IngestionService
from app.services.request_aggregation_service import RequestAggregationService
from app.services.request_query_service import RequestQueryService


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)


@pytest.fixture()
def item_repo(db: Session) -> PatientRequestItemRepository:
    return PatientRequestItemRepository(db)


@pytest.fixture()
def request_repo(db: Session) -> PatientRequestRepository:
    return PatientRequestRepository(db)


@pytest.fixture()
def agg_service(
    request_repo: PatientRequestRepository, item_repo: PatientRequestItemRepository
) -> RequestAggregationService:
    return RequestAggregationService(request_repo, item_repo)


@pytest.fixture()
def ingestion_service(
    db: Session,
    item_repo: PatientRequestItemRepository,
    request_repo: PatientRequestRepository,
    agg_service: RequestAggregationService,
) -> IngestionService:
    return IngestionService(db, item_repo, request_repo, agg_service)


@pytest.fixture()
def query_service(request_repo: PatientRequestRepository) -> RequestQueryService:
    return RequestQueryService(request_repo)


@pytest.fixture()
def client(db: Session) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def make_input(**kwargs) -> dict:
    defaults = {
        "patient_id": "P001",
        "department": "Dermatology",
        "status": "Open",
        "message_text": "Test message",
        "medications": None,
    }
    defaults.update(kwargs)
    return defaults
