"""FastAPI endpoints for search and provider status."""

import os
from collections import OrderedDict, deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from time import monotonic

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, StringConstraints
from typing import Annotated
from pymongo.errors import PyMongoError
from starlette.responses import JSONResponse, Response
from starlette.middleware.base import RequestResponseEndpoint

from app.config import providers
from app.llm.service import ModelChain, RunModels
from app.store import Store
from app.workflow import Result, run_search
from app.youtube import DailyCap, YouTube, YouTubeUnavailable, cache_key


class SearchRequest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
    user_id: str | None = None


class ProviderStatus(BaseModel):
    name: str
    state: str
    until: datetime | None = None
    calls_today: int


class Status(BaseModel):
    providers: list[ProviderStatus]
    last_provider_used: str | None
    youtube_units_today: int
    searches_today: int
    daily_search_cap: int


def create_app(store: Store | None = None) -> FastAPI:
    """Build the application with an optional test store."""
    database = store or Store(os.getenv("MONGODB_URI", "mongodb://localhost:27017/videopick"))
    chain = ModelChain(providers(), database)
    cap = int(os.getenv("DAILY_SEARCH_CAP", "10"))
    requests: OrderedDict[str, deque[float]] = OrderedDict()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await database.initialize()
        try:
            async with httpx.AsyncClient(timeout=12) as http:
                app.state.youtube = YouTube(os.getenv("YOUTUBE_API_KEY", "").strip(), http, database)
                yield
        finally:
            if store is None:
                await database.client.close()

    app = FastAPI(title="VideoPick Agent", lifespan=lifespan)

    @app.middleware("http")
    async def rate_limit(request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Limit requests by connecting IP, excluding the health probe."""
        if request.url.path == "/health":
            return await call_next(request)
        now = monotonic()
        while requests and (next(iter(requests.values()))[-1] <= now - 60 or len(requests) > 10000):
            requests.popitem(last=False)
        ip = request.client.host if request.client else "unknown"
        times = requests.setdefault(ip, deque())
        while times and times[0] <= now - 60:
            times.popleft()
        if len(times) >= 10:
            return JSONResponse({"detail": "Too many requests. Please try again shortly."}, 429,
                                headers={"Retry-After": str(max(1, int(61 + times[0] - now)))})
        times.append(now)
        requests.move_to_end(ip)
        return await call_next(request)

    @app.exception_handler(PyMongoError)
    async def database_error(_request: Request, _error: PyMongoError) -> JSONResponse:
        """Report database failures without disclosing connection details."""
        return JSONResponse({"detail": "Storage is temporarily unavailable."}, status_code=503)

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Check service liveness."""
        return {"status": "ok"}

    @app.get("/providers/status")
    async def status() -> Status:
        """Return cooldowns and UTC-day counters."""
        now = datetime.now(UTC)
        rows = []
        for provider in chain.providers:
            until = (await database.state(provider.name)).get("until")
            cooling = provider.enabled and until is not None and until > now
            rows.append(ProviderStatus(
                name=provider.name, state="disabled" if not provider.enabled else
                "cooling_down" if cooling else "available", until=until if cooling else None,
                calls_today=await database.count(f"llm:{provider.name}"),
            ))
        return Status(providers=rows, last_provider_used=(await database.state("last")).get("name"),
                      youtube_units_today=await database.count("youtube_units"),
                      searches_today=await database.count("searches"), daily_search_cap=cap)

    @app.post("/agent/search")
    async def search(body: SearchRequest) -> Result:
        """Return a cached result or run a new video search."""
        key = cache_key("final", body.query)
        cached = await database.get(key)
        if cached is not None:
            return Result.model_validate(cached).model_copy(update={"from_cache": True})
        if not os.getenv("YOUTUBE_API_KEY", "").strip():
            raise HTTPException(503, "Set YOUTUBE_API_KEY to enable video search.")
        if not await database.increment("searches", cap=cap):
            raise HTTPException(429, "Today's search limit has been reached. Try a previous query or return after midnight UTC.")
        try:
            result = await run_search(body.query, app.state.youtube, RunModels(chain))
        except DailyCap:
            raise HTTPException(429, "Today's YouTube quota has been reached. Try again tomorrow.") from None
        except YouTubeUnavailable as error:
            raise HTTPException(502, str(error)) from None
        await database.put(key, result.model_dump(mode="json"))
        return result

    return app


app = create_app()
