# Case-Service Project Explainer

This document is a full walkthrough of what is in this repository and how it works at runtime.

## 1) What This Project Does

`Case-Service` is a Python backend service that:
- exposes HTTP APIs to create and read "cases" using FastAPI,
- stores case records in PostgreSQL via SQLAlchemy ORM,
- supports asynchronous case processing using Celery workers and Redis,
- tracks a case lifecycle through statuses (`pending -> processing -> completed`, with failure path to `failed`).

## 2) Repository Structure

```text
Case-Service/
  .env
  .gitignore
  docker-compose.yml
  dockerfile
  requirements.txt
  requirements-lock.txt
  PROJECT_EXPLAINER.md
  app/
    __init__.py
    main.py
    api/
      cases.py
    db/
      deps.py
      session.py
    models/
      __init__.py
      base.py
      case.py
    repositories/
      case_repo.py
    schemas/
      case.py
    services/
      case_service.py
    worker/
      __init__.py
      celery_app.py
      tasks.py
```

Notes:
- `__init__.py` files are currently empty and used to mark packages.
- `.venv/` exists locally but is intentionally ignored by git.

## 3) High-Level Architecture

- API layer (`app/api/cases.py`): HTTP endpoints and HTTP error mapping.
- Service layer (`app/services/case_service.py`): business rules and status transitions.
- Repository layer (`app/repositories/case_repo.py`): database CRUD interactions.
- ORM model layer (`app/models/*.py`): table definitions.
- Schema layer (`app/schemas/case.py`): request/response validation contracts.
- DB setup (`app/db/*.py`): SQLAlchemy engine/session and FastAPI dependency.
- Worker layer (`app/worker/*.py`): Celery app setup + async task logic.
- App entrypoint (`app/main.py`): FastAPI app creation, startup hooks, routes.

## 4) Runtime Components and Ports

- FastAPI app:
  - runs on port `8000` (container mapping `8000:8000`)
  - command in Docker image: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
- PostgreSQL:
  - container: `case_service_db`
  - port mapping: `5432:5432`
  - DB name/user/password from compose file
- Redis:
  - container: `case_service_redis`
  - port mapping: `6379:6379`
- Celery worker:
  - container: `case_service_worker`
  - command: `celery -A app.worker.celery_app worker --loglevel=INFO`

## 5) Environment Variables

Defined in `.env`:
- `DATABASE_URL=postgresql+psycopg2://case_user:case_pass@localhost:5432/case_db`
- `CELERY_BROKER_URL=redis://localhost:6379/0`
- `CELERY_RESULT_BACKEND=redis://localhost:6379/0`

Used by code:
- `app/db/session.py`
  - reads `DATABASE_URL`
  - raises `ValueError("DATABASE_URL is not set")` if missing
- `app/worker/celery_app.py`
  - reads `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND`
  - raises `ValueError("CELERY_BROKER_URL is not set")` if missing

Container override behavior:
- In `docker-compose.yml`, `app` and `worker` services override environment values to use `db` and `redis` hostnames inside the Docker network.

## 6) File-by-File Deep Reference

### 6.1 Root Files

#### `requirements.txt`
Top-level dependencies:
- `fastapi==0.115.0`
- `uvicorn[standard]==0.30.6`
- `SQLAlchemy==2.0.36`
- `psycopg2-binary==2.9.11`
- `python-dotenv==1.0.1`
- `celery==5.4.0`
- `redis==5.0.8`

#### `requirements-lock.txt`
Pinned transitive dependencies (for reproducibility), including:
- web stack (`starlette`, `h11`, `httptools`, `websockets`, `watchfiles`)
- validation stack (`pydantic`, `pydantic_core`, `typing_extensions`)
- celery stack (`amqp`, `kombu`, `billiard`, `vine`)

#### `dockerfile`
Build steps:
1. `FROM python:3.11-slim`
2. `WORKDIR /app`
3. Copy/install requirements
4. Copy project
5. Run uvicorn command

#### `docker-compose.yml`
Defines services:
- `db` (PostgreSQL 16)
- `redis` (Redis 7)
- `worker` (Celery worker using project image)
- `app` (FastAPI app using project image)
- volume: `case_service_pgdata`

#### `.gitignore`
Ignored patterns:
- `.venv/`
- `__pycache__/`
- `*.pyc`
- `.pytest_cache/`
- `.env`

#### `.env`
Local development environment values (not committed by default due `.gitignore`).

### 6.2 App Package

#### `app/main.py`
Imports:
- `FastAPI`
- `text` from SQLAlchemy
- `engine` from `app.db.session`
- `Base` and `Case` model import (Case import ensures model metadata registration)
- `cases_router` from `app.api.cases`

Module-level variables/objects:
- `app = FastAPI(title="Case Processing Service", version="1.0.0")`

Functions:
- `on_startup()`
  - startup hook (`@app.on_event("startup")`)
  - calls `Base.metadata.create_all(bind=engine)` to auto-create tables
- `health_check()`
  - route `GET /health`
  - returns `{"status": "ok"}`
- `db_health_check()`
  - route `GET /db-health`
  - opens DB connection and executes `SELECT 1`
  - returns `{"db_status": "ok"}`

Side effects:
- `app.include_router(cases_router)` registers case routes.

#### `app/api/cases.py`
Purpose:
- API endpoint definitions for case actions.

Imports:
- FastAPI primitives: `APIRouter`, `Depends`, `HTTPException`
- SQLAlchemy `Session`
- DB dependency: `get_db`
- schemas: `CaseCreate`, `CaseRead`
- service module: `case_service`
- celery task: `process_case`
- `InvalidStateTransitionError` (imported but currently unused in this file)

Module-level object:
- `router = APIRouter(prefix="/cases", tags=["cases"])`

Endpoint functions:
- `create_case(payload: CaseCreate, db: Session = Depends(get_db))`
  - route: `POST /cases`
  - response model: `CaseRead`
  - status code: `201`
  - action: calls `case_service.create_case`
  - broad exception handler: maps any exception to `HTTP 400`
- `read_case(case_id: int, db: Session = Depends(get_db))`
  - route: `GET /cases/{case_id}`
  - response model: `CaseRead`
  - action: calls `case_service.get_case_or_404`
  - maps `CaseNotFoundError` to `HTTP 404`
- `enqueue_processing(case_id: int, db: Session = Depends(get_db))`
  - route: `POST /cases/{case_id}/process`
  - validates case exists and status is `pending`
  - enqueues Celery task with `process_case.delay(case_id)`
  - returns `{"queued": True, "task_id": task.id}`
  - returns `404` if case not found
  - returns `409` if case status is not pending

Local variables in this file:
- `payload`, `db`, `obj`, `case_id`, `task`

#### `app/db/session.py`
Purpose:
- setup SQLAlchemy engine and session factory.

Imports:
- `os`
- `create_engine`
- `sessionmaker`
- `load_dotenv`

Module-level actions:
- `load_dotenv()` loads `.env` values into environment.

Module-level variables:
- `DATABASE_URL = os.getenv("DATABASE_URL")`
- `engine = create_engine(DATABASE_URL, pool_pre_ping=True)`
- `SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)`

Validation:
- raises `ValueError("DATABASE_URL is not set")` if URL missing.

#### `app/db/deps.py`
Purpose:
- FastAPI dependency to provide DB sessions.

Symbols:
- `get_db() -> Generator[Session, None, None]`
  - creates `db = SessionLocal()`
  - yields to request scope
  - closes in `finally`

#### `app/models/base.py`
Purpose:
- declarative base class for SQLAlchemy ORM models.

Symbols:
- `class Base(DeclarativeBase): pass`

#### `app/models/case.py`
Purpose:
- ORM definition for `cases` table.

Class:
- `class Case(Base):`
  - `__tablename__ = "cases"`

Columns/attributes:
- `id: Mapped[int]`
  - primary key, autoincrement
- `reference_number: Mapped[str]`
  - type `String(100)`
  - indexed, non-null
- `payload: Mapped[dict]`
  - type `JSONB`
  - non-null
- `status: Mapped[str]`
  - type `String(20)`
  - non-null
  - default `"PENDING"` (uppercase) at ORM column definition
  - indexed
- `created_at: Mapped[DateTime]`
  - timezone-aware timestamp
  - default `now()` on server side
- `updated_at: Mapped[DateTime]`
  - timezone-aware timestamp
  - default `now()`
  - auto-updated on row update

Important detail:
- Code in other layers uses lowercase statuses (`pending`, `processing`, `completed`, `failed`), while model default is uppercase `"PENDING"`.

#### `app/models/__init__.py`
- Empty package marker.

#### `app/schemas/case.py`
Purpose:
- Pydantic request and response schemas.

Imports:
- `BaseModel`, `Field`
- `Any`, `Dict`
- `datetime`

Classes:
- `CaseCreate(BaseModel)`
  - `reference_number: str = Field(min_length=1, max_length=100)`
  - `payload: Dict[str, Any]`
- `CaseRead(BaseModel)`
  - `id: int`
  - `reference_number: str`
  - `payload: Dict[str, Any]`
  - `status: str`
  - `created_at: datetime`
  - `updated_at: datetime | None = None`
  - config:
    - `from_attributes = True` (allows building schema from ORM object attributes)

Data structures used:
- dictionary payload (`Dict[str, Any]`) for flexible case content.

#### `app/repositories/case_repo.py`
Purpose:
- data-access layer for `Case`.

Functions:
- `create_case(db: Session, data: CaseCreate) -> Case`
  - creates `obj = Case(...)` with:
    - `reference_number=data.reference_number`
    - `payload=data.payload`
    - `status='pending'`
  - persists using `add`, `commit`, `refresh`
  - returns saved ORM object
- `get_case(db: Session, case_id: int) -> Case | None`
  - uses `db.get(Case, case_id)` to fetch one row by primary key

Local variables:
- `obj`, `db`, `data`, `case_id`

#### `app/services/case_service.py`
Purpose:
- business logic and domain rules.

Imports:
- `Session`
- `Case` model
- repository module `case_repo`
- schemas import `case` (currently unused)
- `CaseCreate`

Exceptions:
- `class CaseNotFoundError(Exception): pass`
- `class InvalidStateTransitionError(Exception): pass`

Functions:
- `create_case(db: Session, data: CaseCreate) -> Case`
  - delegates to repository
- `get_case_or_404(db: Session, case_id: int) -> Case`
  - fetches case via repository
  - raises `CaseNotFoundError` if missing
- `mark_processing(db: Session, case_id: int) -> Case`
  - rule: only from `pending`
  - sets status to `processing`
  - commits and refreshes
- `mark_completed(db: Session, case_id: int) -> Case`
  - rule: only from `processing`
  - sets status to `completed`
  - commits and refreshes
- `mark_failed(db: Session, case_id: int, reason: str | None = None) -> Case`
  - rule: disallow fail from `completed`
  - sets status to `failed`
  - commits and refreshes
  - parameter `reason` exists but is currently unused in persistence

Core domain object:
- `obj` (the `Case` ORM instance) is mutated and persisted as status changes.

#### `app/worker/celery_app.py`
Purpose:
- create/configure Celery application.

Module-level variables:
- `CELERY_BROKER_URL`
- `CELERY_RESULT_BACKEND`
- `celery_app = Celery("case_service", broker=..., backend=...)`

Behavior:
- `load_dotenv()` for local env file support.
- validation for required broker URL.
- `celery_app.autodiscover_tasks(["app.worker"])` auto-loads tasks.

#### `app/worker/tasks.py`
Purpose:
- asynchronous processing logic for cases.

Imports:
- `time`
- `Session`
- `celery_app`
- `SessionLocal`
- service functions `mark_processing`, `mark_completed`, `mark_failed`

Task:
- `@celery_app.task(name="process_case")`
- `def process_case(case_id: int) -> None`
  - opens DB session (`db: Session = SessionLocal()`)
  - marks case `processing`
  - simulates work with `time.sleep(5)`
  - marks case `completed`
  - on any exception:
    - best-effort attempt to `mark_failed(...)`
    - re-raises original exception
  - always closes DB session in `finally`

Local variables:
- `db`, `case_id`, `e`

#### `app/__init__.py` and `app/worker/__init__.py`
- Empty package markers.

## 7) Data Model and State Machine

### `Case` entity fields
- `id`: integer primary key
- `reference_number`: short business identifier string
- `payload`: free-form JSON object
- `status`: lifecycle state string
- `created_at`: creation timestamp
- `updated_at`: update timestamp

### State transitions implemented
- Create case -> `pending`
- Worker starts -> `processing`
- Worker finishes -> `completed`
- Worker error -> `failed`

Enforced transition rules:
- only `pending` can transition to `processing`
- only `processing` can transition to `completed`
- `completed` cannot transition to `failed`

## 8) API Contract Summary

### `POST /cases`
Input schema: `CaseCreate`
```json
{
  "reference_number": "REF-001",
  "payload": { "k": "v" }
}
```
Response schema: `CaseRead`
Status: `201`

### `GET /cases/{case_id}`
Response schema: `CaseRead`
Status: `200` or `404`

### `POST /cases/{case_id}/process`
Behavior:
- validates case exists and is pending
- enqueues `process_case` Celery task

Response:
```json
{
  "queued": true,
  "task_id": "<celery-task-id>"
}
```

Possible statuses:
- `200` success
- `404` case missing
- `409` case not in pending state

### Utility health endpoints
- `GET /health` -> app liveness
- `GET /db-health` -> DB connectivity

## 9) Object Lifecycles

### Request to create case
1. FastAPI parses JSON into `CaseCreate`.
2. `create_case` endpoint calls service.
3. Service calls repository.
4. Repository creates `Case` ORM instance (`obj`), commits, refreshes.
5. FastAPI serializes ORM object to `CaseRead`.

### Request to process case
1. Endpoint validates case and state.
2. Enqueues Celery job with `process_case.delay(case_id)`.
3. Worker task opens DB session.
4. Worker transitions state to `processing`.
5. Worker sleeps for 5 seconds (simulated work).
6. Worker transitions state to `completed`.
7. On failure, worker attempts transition to `failed`.

## 10) Notable Implementation Details

- Table creation happens automatically on app startup via `Base.metadata.create_all(...)`.
- Repository and service layers isolate responsibilities cleanly (data access vs business logic).
- Session handling exists in both API request dependency and worker task using `finally` blocks.
- `InvalidStateTransitionError` import in `app/api/cases.py` is currently unused.
- `reason` parameter in `mark_failed(...)` is currently unused.
- Status casing is inconsistent across layers:
  - model default: `"PENDING"`
  - service/repository checks and assignments: lowercase (`pending`, etc.)
  - this can affect transition checks depending on how the value was set.

## 11) Dependency Map (Who Calls Whom)

- `app/main.py` -> includes `app/api/cases.py`
- `app/api/cases.py` -> uses `app/services/case_service.py`
- `app/services/case_service.py` -> uses `app/repositories/case_repo.py`
- `app/repositories/case_repo.py` -> uses `app/models/case.py`
- `app/api/cases.py` -> enqueues `app/worker/tasks.py:process_case`
- `app/worker/tasks.py` -> uses `app/services/case_service.py`
- DB sessions come from `app/db/session.py`, dependency wrapper in `app/db/deps.py`

## 12) How to Run (Current Setup)

### Local (non-Docker)
1. Ensure PostgreSQL and Redis are running locally on default ports.
2. Ensure `.env` exists with valid URLs.
3. Install dependencies from `requirements.txt`.
4. Start API:
   - `uvicorn app.main:app --reload`
5. Start worker:
   - `celery -A app.worker.celery_app worker --loglevel=INFO`

### Docker Compose
1. `docker compose up --build`
2. API available at `http://localhost:8000`
3. Postgres at `localhost:5432`
4. Redis at `localhost:6379`

## 13) Complete Symbol Inventory (By File)

This section lists top-level symbols you can mention when explaining internals.

### `app/main.py`
- Variables/objects: `app`
- Functions: `on_startup`, `health_check`, `db_health_check`

### `app/api/cases.py`
- Variables/objects: `router`
- Functions: `create_case`, `read_case`, `enqueue_processing`

### `app/db/session.py`
- Variables: `DATABASE_URL`, `engine`, `SessionLocal`

### `app/db/deps.py`
- Functions: `get_db`

### `app/models/base.py`
- Classes: `Base`

### `app/models/case.py`
- Classes: `Case`
- Class attributes: `__tablename__`, `id`, `reference_number`, `payload`, `status`, `created_at`, `updated_at`

### `app/schemas/case.py`
- Classes: `CaseCreate`, `CaseRead`

### `app/repositories/case_repo.py`
- Functions: `create_case`, `get_case`

### `app/services/case_service.py`
- Classes: `CaseNotFoundError`, `InvalidStateTransitionError`
- Functions: `create_case`, `get_case_or_404`, `mark_processing`, `mark_completed`, `mark_failed`

### `app/worker/celery_app.py`
- Variables/objects: `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `celery_app`

### `app/worker/tasks.py`
- Functions/tasks: `process_case`

## 14) Practical Explanation Script (Short Verbal Version)

You can explain the project in this order:
1. "It is a FastAPI service for case records backed by Postgres."
2. "The API layer handles HTTP, service layer handles business rules, repository layer handles DB access."
3. "Cases are stored with JSON payload and state."
4. "A Celery worker asynchronously processes cases via Redis queue."
5. "State transitions are controlled in service functions."
6. "Docker Compose brings up app, worker, Postgres, and Redis together."

## 15) Future Implementation Ideas

### Phase 6 - Production Hardening
- Celery retries
- Exponential backoff
- Idempotency protection
- Task timeouts
- Dead-letter handling

### Phase 7 - Observability
- Structured logging
- Correlation IDs
- Request tracing
- Worker logging consistency
- Health checks for Redis + Worker

### Phase 8 - Testing
- Unit tests for service layer
- Integration tests with test DB
- Celery task testing strategy
- Mocking external calls

### Phase 9 - Advanced DB Design
- Enforce enum status at DB level
- Unique constraints
- Transaction management improvements
- Optimistic locking
- Row-level locking for safe processing

### Phase 10 - Scaling Patterns
- Multiple workers
- Horizontal scaling
- Rate limiting
- Backpressure management
