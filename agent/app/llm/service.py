"""Structured model calls with persistent failover."""

import asyncio
import json
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Any, TypeVar

from langchain_core.messages import BaseMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.config import Provider
from app.store import Store
T = TypeVar("T", bound=BaseModel)


class ModelsUnavailable(Exception):
    """No configured provider completed the request."""


@dataclass
class RunModels:
    """Track the last successful provider for a single search."""

    chain: "ModelChain"
    provider_used: str | None = None

    async def invoke_structured(self, messages: list[BaseMessage], schema: type[T]) -> T:
        """Return a validated structured result and track its provider."""
        result, self.provider_used = await self.chain.invoke(messages, schema)
        return result


class ModelChain:
    """Try configured model endpoints in order."""

    def __init__(self, providers: list[Provider], store: Store) -> None:
        self.providers = providers
        self.store = store

    async def call(self, provider: Provider, messages: list[BaseMessage], schema: type[BaseModel]) -> BaseModel:
        """Invoke a provider and validate its response."""
        if provider.name == "gemini":
            client = ChatGoogleGenerativeAI(
                model=provider.model, api_key=provider.key, timeout=15, max_retries=0,
            )
            return schema.model_validate(await client.with_structured_output(schema).ainvoke(messages))
        client = ChatOpenAI(
            model=provider.model, api_key=provider.key, base_url=provider.base_url,
            timeout=15, max_retries=0,
        )
        if provider.name == "openai":
            return schema.model_validate(
                await client.with_structured_output(schema, method="json_schema").ainvoke(messages)
            )
        instruction = SystemMessage(content="Respond with only a JSON object matching this schema: "
                                    + json.dumps(schema.model_json_schema()))
        reply = await client.ainvoke([instruction, *messages])
        return schema.model_validate_json(reply.text.strip().removeprefix("```json").removesuffix("```").strip())

    async def invoke(self, messages: list[BaseMessage], schema: type[T]) -> tuple[T, str]:
        """Return the first validated provider response."""
        for provider in self.providers:
            if not provider.enabled:
                continue
            now = datetime.now(UTC)
            if (await self.store.state(provider.name)).get("until", now) > now:
                continue
            for attempt in range(2):
                await self.store.increment(f"llm:{provider.name}")
                try:
                    result = schema.model_validate(await asyncio.wait_for(
                        self.call(provider, messages, schema), timeout=20
                    ))
                except Exception as error:
                    status: Any = getattr(error, "status_code", None) or getattr(error, "code", None)
                    transient = isinstance(error, (TimeoutError, ConnectionError)) or (
                        isinstance(status, int) and status >= 500
                    ) or type(error).__name__ in {"APITimeoutError", "APIConnectionError"}
                    if transient and attempt == 0:
                        await asyncio.sleep(0.5 * 2**attempt)
                        continue
                    now = datetime.now(UTC)
                    detail = str(error).lower()
                    daily = ("daily" in detail or "per_day" in detail or "per day" in detail
                             or "tokens per day" in detail or "requests per day" in detail)
                    if transient or daily or status in {401, 403, 429} or "quota" in detail:
                        until = (datetime.combine(now.date() + timedelta(days=1), time(), UTC)
                                 if daily else now + timedelta(seconds=60))
                        await self.store.cool(provider.name, until)
                    break
                await self.store.used(provider.name)
                return result, provider.name
        raise ModelsUnavailable()
