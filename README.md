# Clinic Inbox

A patient message management system that ingests inbox items from an external clinic platform and groups them into consolidated patient requests for doctors to review.

---

## Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2.x |
| Database | SQLite (prototype) / PostgreSQL (production) |
| Migrations | Alembic |
| Frontend | Angular 17 (standalone components) |
| Live updates | WebSocket |
| Tests | pytest, FastAPI TestClient |

---

## Running the project

### 1. Backend

```bash
cd clinic-inbox

# Install dependencies
pip install -r requirements.txt

# Apply database migrations
python -m alembic upgrade head

# Start the API server
python -m uvicorn app.main:app --reload --port 8000
```

- Swagger UI: http://localhost:8000/docs
- ReDoc:       http://localhost:8000/redoc
- WebSocket:   ws://localhost:8000/ws/requests

### 2. Frontend

Open a second terminal:

```bash
cd frontend

npm install
npm start
```

- Dashboard: http://localhost:4200

---

## Running the tests

```bash
cd clinic-inbox
python -m pytest tests/ -v
```

All 30 tests use an in-memory SQLite database and run without any external dependencies.

---

## Sample ingest call

```bash
curl -X POST http://localhost:8000/api/v1/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {
        "patient_id": "P001",
        "department": "Dermatology",
        "status": "Open",
        "message_text": "Rash on left arm",
        "medications": ["hydrocortisone"]
      }
    ]
  }'
```

---

## Project structure

```
clinic-inbox/
├── app/
│   ├── api/
│   │   ├── dependencies.py                      # FastAPI DI providers
│   │   └── v1/
│   │       ├── inbox.py                         # POST /api/v1/ingest
│   │       └── requests.py                      # GET  /api/v1/requests
│   ├── core/
│   │   ├── config.py                            # Pydantic settings (.env)
│   │   ├── database.py                          # SQLAlchemy engine + Base
│   │   └── websocket_manager.py                 # In-process WS broadcast
│   ├── domain/
│   │   ├── enums.py                             # Department, ItemStatus, RequestStatus
│   │   ├── exceptions.py                        # Domain exceptions
│   │   └── models.py                            # ORM models (PatientRequest, PatientRequestItem)
│   ├── repositories/
│   │   ├── patient_request_item_repository.py   # SQL for patient_request_items
│   │   └── patient_request_repository.py        # SQL for patient_requests
│   ├── schemas/
│   │   ├── patient_request_item.py              # Input / output Pydantic models
│   │   └── patient_request.py
│   ├── services/
│   │   ├── ingestion_service.py                 # Batch processing + transaction boundary
│   │   ├── request_aggregation_service.py       # Grouping invariant
│   │   └── request_query_service.py             # Read-only queries
│   ├── websocket/
│   │   └── request_updates.py                   # WS /ws/requests endpoint
│   └── main.py
├── tests/
│   ├── conftest.py                              # Shared fixtures (in-memory DB, StaticPool)
│   ├── test_grouping.py
│   ├── test_closing.py
│   ├── test_department_reassignment.py
│   └── test_api.py
├── migrations/
│   └── versions/
│       └── 346c102cbfa7_create_initial_tables.py
├── docs/
│   ├── design.md
│   └── design.pdf
├── .env
├── alembic.ini
├── pyproject.toml
└── requirements.txt
```

---

## Key design decisions

- **One open `PatientRequest` per `(patient_id, department)` pair** — enforced by `RequestAggregationService`
- **External item ID as PK** — makes re-ingestion idempotent by design
- **Single transaction per batch** — all items commit or roll back together
- **WebSocket broadcast** after every ingest — dashboard refreshes live without polling
- **Repository pattern** — all SQL isolated from business logic, easy to swap DB in tests

See `docs/design.pdf` for the full design document.
