"""Provider failover uses saved cooldowns and skips disabled entries."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import BaseModel

from app.config import Provider
from app.llm.service import ModelChain, ModelsUnavailable, RunModels


class Result(BaseModel):
    answer: str


class RateLimited(Exception):
    status_code = 429


async def test_rate_limit_fails_over() -> None:
    store = SimpleNamespace(state=AsyncMock(return_value={}), cool=AsyncMock(),
                            increment=AsyncMock(), used=AsyncMock())
    chain = ModelChain([Provider("gemini", "test", "fake"), Provider("groq", "test", "fake")], store)
    chain.call = AsyncMock(side_effect=[RateLimited(), Result(answer="ok")])
    run = RunModels(chain)
    assert (await run.invoke_structured([], Result)).answer == "ok"
    assert run.provider_used == "groq"
    assert store.cool.await_args.args[0] == "gemini"


async def test_empty_key_and_exhaustion() -> None:
    chain = ModelChain([Provider("gemini", "test", "")], SimpleNamespace())
    chain.call = AsyncMock()
    with pytest.raises(ModelsUnavailable):
        await RunModels(chain).invoke_structured([], Result)
    chain.call.assert_not_awaited()
