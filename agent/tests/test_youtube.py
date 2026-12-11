"""YouTube requests are deduplicated, cached and counted."""

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import httpx

from app.youtube import YouTube


async def test_cached_search_and_details() -> None:
    values: dict[str, Any] = {}

    async def put(key: str, value: Any) -> None:
        values[key] = value

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"items": [{"id": {"videoId": "test"}}] * 2})
        if request.url.path.endswith("/channels"):
            return httpx.Response(200, json={"items": [{"id": "demo", "statistics": {"subscriberCount": "100"}}]})
        return httpx.Response(200, json={"items": [{
            "id": "test", "snippet": {"title": "Tutorial", "channelTitle": "Demo", "channelId": "demo",
            "publishedAt": "2025-01-01T00:00:00Z"}, "statistics": {"viewCount": "50"},
            "contentDetails": {"duration": "PT10M"},
        }]})

    store = SimpleNamespace(get=AsyncMock(side_effect=values.get), put=put,
                            increment=AsyncMock(return_value=True))
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        service = YouTube("fake", http, store)
        first = await service.search(["Tutorial"])
        assert first == await service.search([" tutorial "])
        assert len(first) == 1 and first[0].duration_seconds == 600
        assert [call.args[1] for call in store.increment.await_args_list] == [100, 1, 1]
        assert first[0].subscribers == 100
