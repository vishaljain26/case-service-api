import os
import pytest
from dotenv import load_dotenv
from httpx import AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.deps import get_db
from app.models.base import Base

# Load test env
load_dotenv(".env.test")

TEST_DATABASE_URL = os.getenv("DATABASE_URL")
if not TEST_DATABASE_URL:
    raise RuntimeError("DATABASE_URL not set for tests (check .env.test)")

engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create schema once per test session
@pytest.fixture(scope="session", autouse=True)
def _create_test_schema():
    Base.metadata.create_all(bind=engine)
    yield
    # Optional: drop tables after all tests
    # Base.metadata.drop_all(bind=engine)

# Clean DB between tests
@pytest.fixture(autouse=True)
def _clean_db():
    with engine.begin() as conn:
        # TRUNCATE all tables you use (add more if you add more models later)
        conn.execute(text("TRUNCATE TABLE cases RESTART IDENTITY CASCADE;"))
    yield

# Override FastAPI dependency to use test DB
@pytest.fixture(autouse=True)
def _override_get_db():
    def override():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    yield
    app.dependency_overrides.clear()

@pytest.fixture
async def client():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac