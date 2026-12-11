"""Agent HTTP routes with a mocked database."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_validation_and_limit() -> None:
    store = SimpleNamespace(initialize=AsyncMock())
    with TestClient(create_app(store)) as client:
        assert client.get("/health").status_code == 200
        for _ in range(10):
            assert client.post("/agent/search", json={"query": "  "}).status_code == 422
        assert client.post("/agent/search", json={"query": "valid"}).status_code == 429
