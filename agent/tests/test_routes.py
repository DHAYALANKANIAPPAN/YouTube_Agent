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


def test_cached_search_bypasses_credentials_and_quota(monkeypatch) -> None:
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    store = SimpleNamespace(
        initialize=AsyncMock(),
        get=AsyncMock(return_value={
            "best_video": None, "scores": None, "explanation": "No eligible videos were found.",
            "runner_ups": [], "provider_used": None, "llm_used": False, "warnings": [],
        }),
        increment=AsyncMock(),
    )
    with TestClient(create_app(store)) as client:
        response = client.post("/agent/search", json={"query": "Go concurrency"})
    assert response.status_code == 200
    assert response.json()["from_cache"] is True
    store.increment.assert_not_awaited()
