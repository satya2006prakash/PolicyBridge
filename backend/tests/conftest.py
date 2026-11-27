"""
PolicyBridge AI — Shared Pytest Configuration and Fixtures
Provides isolated SQLite in-memory database (StaticPool) and temp file storage per test.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.limiter import limiter
from app.core.security import hash_password
from app.db.session import get_db
from app.main import app
from app.models.models import Base, User

limiter.enabled = False

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(engine, "connect")
def _enable_fk(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_env(tmp_path):
    """Reset in-memory DB and isolate local file storage per test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    old_storage = settings.storage_path
    old_chroma = settings.chroma_db_path
    settings.storage_path = str(tmp_path / "uploads")
    settings.chroma_db_path = str(tmp_path / "chroma_db")
    yield
    settings.storage_path = old_storage
    settings.chroma_db_path = old_chroma


def seed_user(name: str, email: str, password: str, role: str, is_active: bool = True) -> User:
    db = TestingSessionLocal()
    user = User(
        name=name,
        email=email,
        password_hash=hash_password(password),
        role=role,
        is_active=is_active,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    db.close()
    return user


def login_user(email: str, password: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]
