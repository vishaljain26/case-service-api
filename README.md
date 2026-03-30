# Case Service API

FastAPI backend for creating, retrieving, and asynchronously processing case records. The project uses PostgreSQL for persistence, SQLAlchemy for data access, Redis and Celery for background jobs, and Docker Compose for local orchestration.

## Features

- Create and fetch case records through a REST API
- Track case lifecycle states: `pending`, `processing`, `completed`, and `failed`
- Queue background processing jobs with Celery
- Persist data in PostgreSQL with a layered service/repository structure
- Run the full stack locally with Docker Compose
- Test API and worker flows with `pytest`

## Tech Stack

- Python 3.11
- FastAPI
- SQLAlchemy
- PostgreSQL
- Redis
- Celery
- Docker Compose
- Pytest

## Project Structure

```text
app/
  api/            # FastAPI routes
  db/             # SQLAlchemy engine/session and dependencies
  models/         # ORM models
  repositories/   # Data access layer
  schemas/        # Pydantic request/response models
  services/       # Business logic and state transitions
  worker/         # Celery app and background tasks
tests/            # API and async processing tests
```

## Running Locally

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment variables

Create a `.env` file with values like:

```env
DATABASE_URL=postgresql+psycopg2://case_user:case_pass@localhost:5432/case_db
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
```

### 3. Start infrastructure

You can run the full stack with Docker Compose:

```bash
docker compose up --build
```

This starts:

- API on `http://localhost:8000`
- PostgreSQL on `localhost:5432`
- Redis on `localhost:6379`
- Celery worker for background processing

## API Endpoints

### Health checks

- `GET /health`
- `GET /db-health`

### Cases

- `POST /cases` to create a case
- `GET /cases/{case_id}` to fetch a case
- `POST /cases/{case_id}/process` to queue background processing

### Example create request

```bash
curl -X POST http://localhost:8000/cases \
  -H "Content-Type: application/json" \
  -d '{
    "reference_number": "TX-2026-001",
    "payload": {
      "amount": 150,
      "type": "traffic_violation"
    }
  }'
```

### Example process request

```bash
curl -X POST http://localhost:8000/cases/1/process
```

## Async Processing Flow

1. A case is created with status `pending`.
2. The `/cases/{case_id}/process` endpoint enqueues a Celery task.
3. The worker moves the case to `processing`.
4. After simulated work completes, the case is marked `completed`.
5. If processing fails, the worker attempts to mark the case `failed`.

## Running Tests

Make sure your test database is configured in `.env.test`, then run:

```bash
pytest
```

The test setup includes safety checks to avoid running against a non-test database.

## Notes

- Tables are created on app startup.
- The worker task currently simulates background work with a short sleep.
- The repository history is organized step-by-step to show the project evolution over time.
