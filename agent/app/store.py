"""Mongo-backed state shared by service workers."""

from datetime import UTC, datetime, timedelta
from typing import Any

from pymongo import AsyncMongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError


class Store:
    """Persist cooldowns, daily counters and expiring cache entries."""

    def __init__(self, uri: str) -> None:
        self.client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
            uri, tz_aware=True, serverSelectionTimeoutMS=3000
        )
        self.db = self.client.get_default_database(default="videopick")

    async def initialize(self) -> None:
        """Create the cache expiration index."""
        await self.db.search_cache.create_index("expires", expireAfterSeconds=0)

    async def state(self, name: str) -> dict[str, Any]:
        """Read saved provider state."""
        return await self.db.provider_state.find_one({"_id": name}) or {}

    async def cool(self, name: str, until: datetime) -> None:
        """Extend a provider's cooldown."""
        await self.db.provider_state.update_one({"_id": name}, {"$max": {"until": until}}, upsert=True)

    async def used(self, name: str) -> None:
        """Record the most recent successful model call."""
        await self.db.provider_state.update_one({"_id": "last"}, {"$set": {"name": name}}, upsert=True)

    async def increment(self, name: str, amount: int = 1, cap: int | None = None) -> bool:
        """Atomically reserve capacity in today's UTC counter."""
        key = {"_id": f"{datetime.now(UTC).date()}:{name}"}
        if cap is None:
            await self.db.counters.update_one(key, {"$inc": {"count": amount}}, upsert=True)
            return True
        if amount > cap:
            return False
        try:
            record = await self.db.counters.find_one_and_update(
                {**key, "count": {"$lte": cap - amount}}, {"$inc": {"count": amount}},
                upsert=True, return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError:
            record = await self.db.counters.find_one_and_update(
                {**key, "count": {"$lte": cap - amount}}, {"$inc": {"count": amount}},
                return_document=ReturnDocument.AFTER,
            )
        return record is not None

    async def count(self, name: str) -> int:
        """Read today's UTC counter."""
        record = await self.db.counters.find_one({"_id": f"{datetime.now(UTC).date()}:{name}"})
        return record["count"] if record else 0

    async def get(self, key: str) -> Any:
        """Return a cached value if its expiration time has not passed."""
        record = await self.db.search_cache.find_one({"_id": key, "expires": {"$gt": datetime.now(UTC)}})
        return record["value"] if record else None

    async def put(self, key: str, value: Any) -> None:
        """Save a value for 24 hours."""
        await self.db.search_cache.update_one(
            {"_id": key}, {"$set": {"value": value, "expires": datetime.now(UTC) + timedelta(days=1)}},
            upsert=True,
        )
