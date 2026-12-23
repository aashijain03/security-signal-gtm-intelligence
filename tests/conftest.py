from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import SessionLocal, configure_database
from app.main import app

SAMPLE_CSV = Path(__file__).parent.parent / "data" / "sample_companies.csv"


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path, monkeypatch):
    """Fresh database per test, and never a real API key, even if .env has one."""
    url = f"sqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-opus-5-6")
    monkeypatch.setenv("ANTHROPIC_EFFORT", "medium")
    monkeypatch.setenv("ANTHROPIC_MAX_RETRIES", "2")
    monkeypatch.setenv("ANTHROPIC_OUTPUT_ATTEMPTS", "2")
    monkeypatch.setenv("RESEARCH_MODE", "auto")
    monkeypatch.setenv("WEBHOOK_SECRET", "test-secret")
    monkeypatch.setenv("STALE_AFTER_DAYS", "180")
    monkeypatch.setenv("MAX_CSV_BYTES", "5242880")
    monkeypatch.setenv("MAX_CSV_ROWS", "2000")
    get_settings.cache_clear()
    engine = configure_database(url)
    yield
    engine.dispose()
    get_settings.cache_clear()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
