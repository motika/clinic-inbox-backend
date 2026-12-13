# Clinic Inbox — Design Document

---

## 1. Overview

A medical clinic network receives batches of patient inbox items (questions, medication refills, etc.) from an external system. The platform must organise these items so doctors see a single consolidated **patient request** per patient per department, rather than a flood of individual messages.

This document covers the data model, API design, core business logic, assumptions, and trade-offs between the prototype and a production-grade system.

---

## 1.1 Architecture

[[ARCH_DIAGRAM]]

---

## 2. Data Model

### 2.1 Entities

#### `PatientRequest`

The consolidated view a doctor sees. One open request exists per `(patient_id, department)` pair at any time.

| Column | Type | Notes |
|---|---|---|
| `id` | `UUID` (str) | Internal PK, generated on creation |
| `patient_id` | `str` | Identifier from the source system |
| `department` | `str` | `Dermatology` / `Radiology` / `Primary` |
| `status` | `str` | `Open` / `Closed` |
| `created_at` | `datetime (UTC)` | Set on insert |
| `updated_at` | `datetime (UTC)` | Bumped whenever any child item changes |

#### `PatientRequestItem`

A single message or medication-refill submitted by a patient.

| Column | Type | Notes |
|---|---|---|
| `id` | `str` | For deterministic updates, `external_item_id` is required. For demo-only seed data, the backend may generate an internal UUID when omitted, but such items cannot be reconciled across future batches. |
| `patient_id` | `str` | |
| `message_text` | `text` (nullable) | Preserved on close for reference |
| `medications` | `text` (nullable) | JSON-encoded `list[str]` |
| `department` | `str` | Current department (may differ from original if reassigned) |
| `status` | `str` | `Open` / `Closed` |
| `request_id` | `UUID` FK | → `PatientRequest` |
| `created_at` | `datetime (UTC)` | |
| `updated_at` | `datetime (UTC)` | |

### 2.2 Entity-Relationship

[[ERD_DIAGRAM]]

### 2.3 Core Grouping Invariant

> **At most one `Open` `PatientRequest` per `(patient_id, department)` pair at any time.**

A new open request for the same pair is only created after the previous one is closed. Closed requests are never deleted — they are medical history.

### 2.4 Schema Migrations

Tables are managed with **Alembic**. A single migration (`create_initial_tables`) creates both tables, the `patient_id` index, and the foreign key. Run before starting the server:

```bash
alembic upgrade head
```

---

## 3. API Design

### 3.1 Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/ingest` | Ingest a batch of patient request items |
| `GET` | `/api/v1/requests` | List patient requests |
| `GET` | `/api/v1/requests/{id}` | Get a single request with its items |
| `WS` | `/ws/requests` | WebSocket — push `{"type":"refresh"}` after each ingest |

All REST endpoints are versioned under `/api/v1`. API docs are auto-generated at `/docs` (Swagger UI) and `/redoc`.

### 3.2 POST /api/v1/ingest

**Request**
```json
{
  "items": [
    {
      "id": "ext-001",
      "patient_id": "P123",
      "department": "Dermatology",
      "status": "Open",
      "message_text": "Recurring rash on left arm",
      "medications": ["hydrocortisone"]
    }
  ]
}
```

**Response**
```json
{ "processed": 1 }
```

**Validation**
- `department` must be one of `Dermatology`, `Radiology`, `Primary` (validated by Pydantic enum)
- `status` must be `Open` or `Closed`
- `id` is the external ID from the source system (PK) — required for deterministic reconciliation
- Empty batch (`items: []`) returns HTTP 422

### 3.3 GET /api/v1/requests

**Query parameters**

| Parameter | Default | Description |
|---|---|---|
| `department` | — | Filter by department |
| `status` | `Open` | Filter by request status |

**Response** — list of `PatientRequestOut`:
```json
[
  {
    "id": "uuid",
    "patient_id": "P123",
    "department": "Dermatology",
    "status": "Open",
    "created_at": "2026-06-02T09:00:00+00:00",
    "updated_at": "2026-06-02T09:15:00+00:00",
    "items": [
      {
        "id": "ext-001",
        "patient_id": "P123",
        "message_text": "Recurring rash on left arm",
        "medications": ["hydrocortisone"],
        "department": "Dermatology",
        "status": "Open"
      }
    ]
  }
]
```

Results are ordered by `patient_id` ascending. Items within each request are sorted by `updated_at` descending (newest first).

### 3.4 WebSocket /ws/requests

The frontend connects once on load. After every successful ingest the server broadcasts:

```json
{ "type": "refresh" }
```

The client re-fetches `GET /api/v1/requests` on receipt. This keeps the protocol simple — no delta patching, no per-client state.

---

## 4. Ingestion Logic

### 4.1 Processing Flow

```
POST /api/v1/ingest
  └─ IngestionService.ingest_batch()           <- owns the transaction
       ├─ for each item in batch:
       │    item_id = inp.id ?? uuid4()
       │    existing = PatientRequestItemRepository.get_by_id(item_id)
       │
       │    if NEW item:
       │      request = RequestAggregationService.get_or_create_request(patient, dept)
       │      PatientRequestItemRepository.add(item -> request)
       │      touch_request(request.id)
       │      if status == Closed -> maybe_close_request(request.id)
       │
       │    if EXISTING item:
       │      if department changed -> handle_reassignment()
       │      update message / medications / status
       │      touch_request(item.request_id)
       │      maybe_close_request(item.request_id)
       │
       └─ db.commit()   <- single commit for the entire batch
```

### 4.2 Department Reassignment

When an item's department changes:

1. Detach item from old request (`request_id = NULL`, flush)
2. Call `maybe_close_request(old_request_id)` — closes it if no open items remain
3. Call `get_or_create_request(patient_id, new_department)`
4. Attach item to new request

### 4.3 Request Closing

`maybe_close_request` runs after every item mutation:

```python
open_count = COUNT(patient_request_items WHERE request_id = X AND status = 'Open')
if open_count == 0:
    request.status = 'Closed'
```

This handles all cases: last item closed, last item reassigned away, item created already-closed.

### 4.4 Idempotency

Re-ingesting the same item with the same content is a no-op — the external item ID is used as the primary key. Re-ingesting different content updates the item.

---

## 5. Assumptions

### 5.1 Item Identity (External ID)

The assignment describes item updates across batches but does not define item identity.

The implementation assumes each inbox item arrives with a **stable `external_item_id`** supplied by the source system. Without a stable identifier, updates, closures, and department reassignments cannot be reconciled deterministically — it becomes impossible to distinguish an updated item from a new one submitted by the same patient.

A production integration would require the source system to either provide a stable identifier, or agree on an explicit reconciliation strategy (e.g. full-replace per patient per batch).

### 5.2 Scale

| Dimension | Assumed value | Rationale |
|---|---|---|
| Active patients | ~10 000 | Typical small-to-medium clinic network |
| Doctors (users) | ~20 | Doctors are the end-users of the GET endpoints — they query open requests for their department to review and act on patient messages |
| Departments | 3 (fixed) | Dermatology, Radiology, Primary |
| Batch size | <= 500 items | Periodic sync from external system |
| Batch frequency | Every few minutes | Not real-time streaming |
| Concurrent writers | 1 server process | Single-server prototype |

### 5.3 Ordering and Consistency

- A production system should use `source_updated_at` or `source_version` to ignore stale updates and avoid overwriting newer state with older data.
- The external source system is the owner of item identity. Its IDs are assumed globally unique and stable.
- The ingest endpoint processes each batch in a **single transaction** — either all items commit or none do.

### 5.4 Authentication

Not implemented. The prototype assumes an internal trusted network. Production would require per-doctor authentication (see section 6).

### 5.5 Departments

Departments are a fixed Pydantic enum. A `departments` configuration table would be more flexible for production.

### 5.6 Item Content on Close

Closing a `PatientRequestItem` marks it `Closed` but **preserves `message_text` and `medications`** so doctors can reference the content after the fact.

### 5.7 Deployment

Containerisation and orchestration (Docker, Kubernetes, CI/CD pipelines) are **out of scope** for this prototype. The backend is started directly with `uvicorn` and the frontend with `ng serve`. A production deployment would require:

- Docker images for the backend and frontend
- A container orchestration layer (Kubernetes or ECS) for scaling and health-check restarts
- A CI/CD pipeline (GitHub Actions / GitLab CI) for automated testing, migration, and deployment

---

## 6. Trade-offs: Prototype vs Production

### 6.1 Database

| Area | Prototype | Production |
|---|---|---|
| Engine | SQLite (single file) | PostgreSQL |
| Concurrency | Serialised writes (SQLite limitation) | Row-level locking, read replicas |
| Migrations | Single Alembic migration | CI-gated migration pipeline |
| JSON columns | Stored as `TEXT`, decoded at read time | Native `JSONB` column (PostgreSQL) |
| Connection pool | `NullPool` (Alembic) / default (app) | `AsyncAdaptedQueuePool` with max_overflow |

**Why it matters:** SQLite serialises all writes, which is fine for infrequent sync batches but would become a bottleneck under concurrent ingestion workers. PostgreSQL also supports `JSONB` operators for querying medications without a full table scan.

### 6.2 Live Updates

| Area | Prototype | Production |
|---|---|---|
| Mechanism | WebSocket, in-process `ConnectionManager` | WebSocket + Redis pub/sub |
| Multi-process | Breaks — each worker has its own connection list | Redis fan-out works across any number of workers |
| Reconnect | Client retries after 3 s | Same, plus server-side heartbeat |

**Why it matters:** A production deployment with multiple uvicorn workers would have each worker holding its own set of WebSocket connections. A broadcast from worker A would not reach clients connected to worker B. Redis pub/sub solves this.

### 6.3 Ingestion

| Area | Prototype | Production |
|---|---|---|
| Transport | Direct `POST /api/v1/ingest` (HTTP) | Message queue (RabbitMQ) |
| Processing | Synchronous, in the HTTP request | Async workers consuming from the queue |
| Error handling | Whole batch rolls back on any error | Dead-letter queue for bad items, partial success |
| Deduplication | Keyed on external item ID (PK) | Same + idempotency key TTL store for at-least-once delivery |
| Throughput | ~hundreds of items/s | Horizontal worker scaling |

**Why a message queue (RabbitMQ) in production?**

The current design requires the external clinic system to make a synchronous HTTP call and wait for a response. This creates tight coupling between the two systems:

- If the backend is temporarily unavailable (deployment, crash), the external system gets an error and must retry manually.
- If the backend is slow (large batch, DB contention), the external system blocks.
- There is no built-in backpressure — a flood of batches hits the API directly.

With **RabbitMQ** as a broker, the external system publishes batch messages to a queue and immediately gets an acknowledgement. Backend workers consume from the queue independently:

- **Decoupling** — the source system and the backend can be deployed, restarted, or scaled independently.
- **Durability** — messages are persisted in the queue; a backend restart does not lose a batch.
- **Backpressure** — the queue absorbs spikes; workers process at their own pace.
- **Retry logic** — failed messages are re-queued automatically (with a dead-letter queue for permanently bad messages).
- **Scalability** — add more worker processes to increase throughput without changing the API contract.

### 6.4 Authentication, Authorisation and Encryption

| Area | Prototype | Production |
|---|---|---|
| Auth | None | OAuth 2.0 / OIDC per doctor |
| Authorisation | None | Department-scoped RBAC |
| Audit log | `created_at` / `updated_at` on rows | Dedicated event log (who viewed, who edited, when) |
| HTTP transport | Plain HTTP | HTTPS (TLS 1.2+) — mandatory for patient data |
| Database connections | Unencrypted (local SQLite) | Encrypted PostgreSQL connections (`sslmode=require`) |

**Why it matters:** Patient messages are sensitive medical data. Both the HTTP layer and the database connection must be encrypted in any environment outside a fully isolated private network. Regulatory frameworks (HIPAA, GDPR) treat unencrypted transmission of medical records as a violation.

### 6.5 API Maturity

| Area | Prototype | Production |
|---|---|---|
| Pagination | None — returns all rows | Cursor-based pagination (`after_id`, `limit`) |
| Filtering | Department + status only | Full filtering (date range, patient search) |
| Versioning | `/api/v1/` prefix | Maintained alongside `/api/v2/` with deprecation headers |
| Rate limiting | None | Per-doctor rate limiting (e.g. via API Gateway) |
| OpenAPI spec | Auto-generated by FastAPI | Committed to repo, validated in CI |

### 6.6 Monitoring

Observability is not implemented in the prototype. A production system should expose the following metrics:

| Metric | Description | Why it matters |
|---|---|---|
| **Batch processing latency** | Time from `POST /ingest` received to `db.commit()` completed | Detects slow ingestion before it blocks the external sync schedule |
| **Failed batches** | Count of ingestion requests that raised an exception and were rolled back | Early warning of data quality issues or schema mismatches from the source system |
| **Number of open requests** | Current count of `PatientRequest` rows with `status = Open`, broken down by department | Operational health — a sudden spike may indicate a batch loop or patient surge |
| **Request closure rate** | Rate at which open requests transition to `Closed` over time | Clinical throughput indicator — a falling rate may mean doctors are falling behind |

In production these would be emitted as Prometheus metrics (or equivalent) and surfaced in a Grafana dashboard, with alert thresholds on failed batches and batch latency.

### 6.7 Testing

| Area | Prototype | Production |
|---|---|---|
| Unit tests | 30 tests, in-memory SQLite, `StaticPool` | Same pattern |
| Integration tests | FastAPI `TestClient` with overridden `get_db` | Against a real PostgreSQL test container |
| Frontend tests | None | Jasmine/Jest unit + Playwright e2e |
| Contract tests | None | Pact or schemathesis against OpenAPI spec |
| CI | Not configured | GitHub Actions / GitLab CI — lint, test, migrate, build |

---

## 7. Component Responsibilities

| Component | File | Responsibility |
|---|---|---|
| `IngestionService` | `services/ingestion_service.py` | Batch orchestration, transaction boundary, UUID assignment |
| `RequestAggregationService` | `services/request_aggregation_service.py` | Grouping invariant (get-or-create, maybe-close) |
| `RequestQueryService` | `services/request_query_service.py` | Read-only queries, raises `RequestNotFoundError` |
| `PatientRequestItemRepository` | `repositories/patient_request_item_repository.py` | All SQL for `patient_request_items` |
| `PatientRequestRepository` | `repositories/patient_request_repository.py` | All SQL for `patient_requests` |
| `ConnectionManager` | `core/websocket_manager.py` | In-process WebSocket broadcast, dead-connection pruning |
| `Settings` | `core/config.py` | Pydantic settings loaded from `.env`, cached with `lru_cache` |

---

## 8. Key Design Decisions

### Separate aggregation service
`RequestAggregationService` is intentionally separate from `IngestionService` so the grouping invariant has a single owner and can be tested without the complexity of batch processing.

### Single transaction per batch
The entire batch commits or rolls back together. This is simpler and safer for a single-server prototype. A production system with a dead-letter queue would commit per-item instead.

### `updated_at` touched on item change
Whenever any `PatientRequestItem` in a request changes, the parent `PatientRequest.updated_at` is explicitly bumped. This gives the dashboard an accurate "last activity" signal without a separate aggregate query.

### `StaticPool` in tests
SQLite `:memory:` creates a new database per connection by default. `StaticPool` forces a single connection to be reused, so `create_all` and subsequent queries share the same in-memory database. This is a well-known pattern for reliable in-memory SQLite testing.
