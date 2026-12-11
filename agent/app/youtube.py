"""YouTube Data API metadata and request accounting."""

import hashlib
import re
from datetime import datetime
from typing import Any

from httpx import AsyncClient, HTTPError
from pydantic import BaseModel

from app.store import Store


class DailyCap(Exception):
    """The UTC daily quota or search allowance has been reached."""


class YouTubeUnavailable(Exception):
    """YouTube metadata could not be retrieved."""


class PublicVideo(BaseModel):
    """Public video metadata returned by the official API."""

    video_id: str
    title: str
    channel: str
    url: str
    published_at: datetime
    duration_seconds: int
    views: int
    likes: int
    thumbnail_url: str


class Video(PublicVideo):
    """Metadata used internally for ranking."""

    description: str = ""
    subscribers: int = 0


def cache_key(namespace: str, query: str) -> str:
    """Hash case-folded, whitespace-normalized input."""
    return namespace + ":" + hashlib.sha256(" ".join(query.casefold().split()).encode()).hexdigest()


def duration_seconds(value: str) -> int:
    """Convert YouTube's ISO duration to seconds."""
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value)
    return sum(int(part or 0) * scale for part, scale in zip(match.groups(), (86400, 3600, 60, 1))) if match else 0


class YouTube:
    """Search and hydrate deduplicated video IDs."""

    def __init__(self, key: str, http: AsyncClient, store: Store) -> None:
        self.key = key
        self.http = http
        self.store = store

    async def items(self, endpoint: str, units: int, **params: str) -> list[dict[str, Any]]:
        """Reserve units before contacting YouTube."""
        if not self.key:
            raise YouTubeUnavailable("Set YOUTUBE_API_KEY to enable video search.")
        if not await self.store.increment("youtube_units", units, cap=10000):
            raise DailyCap()
        try:
            response = await self.http.get(
                "https://www.googleapis.com/youtube/v3/" + endpoint, params={**params, "key": self.key}
            )
            response.raise_for_status()
            return response.json()["items"]
        except HTTPError as error:
            if getattr(error, "response", None) is not None and "quotaExceeded" in error.response.text:
                raise DailyCap() from None
            raise YouTubeUnavailable("YouTube search is temporarily unavailable.") from None

    async def search(self, queries: list[str]) -> list[Video]:
        """Read cached IDs and details, fetching only missing metadata."""
        ids: dict[str, None] = {}
        for query in queries:
            key = cache_key("youtube-search", query)
            found = await self.store.get(key)
            if found is None:
                rows = await self.items("search", 100, part="snippet", type="video", maxResults="10", q=query)
                found = [row["id"]["videoId"] for row in rows if row.get("id", {}).get("videoId")]
                await self.store.put(key, found)
            ids.update(dict.fromkeys(found))
        values = {}
        missing = []
        for video_id in ids:
            cache_id = "youtube-video:" + video_id
            cached = await self.store.get(cache_id)
            if cached is None:
                missing.append(video_id)
            else:
                values[video_id] = cached
        for offset in range(0, len(missing), 50):
            batch = missing[offset:offset + 50]
            rows = await self.items("videos", 1, part="snippet,statistics,contentDetails", id=",".join(batch))
            channel_ids = list(dict.fromkeys(
                row["snippet"]["channelId"] for row in rows if row.get("snippet", {}).get("channelId")
            ))
            subscribers = await self.channel_sizes(channel_ids)
            for row in rows:
                stats = row.get("statistics", {})
                if "viewCount" not in stats:
                    continue
                snippet = row["snippet"]
                video = Video(
                    video_id=row["id"], title=snippet["title"], channel=snippet["channelTitle"],
                    url="https://www.youtube.com/watch?v=" + row["id"], published_at=snippet["publishedAt"],
                    duration_seconds=duration_seconds(row["contentDetails"]["duration"]),
                    views=int(stats["viewCount"]), likes=int(stats.get("likeCount", 0)),
                    thumbnail_url=snippet.get("thumbnails", {}).get("high", snippet.get("thumbnails", {}).get("default", {})).get("url", ""),
                    description=snippet.get("description", "")[:1200],
                    subscribers=subscribers.get(snippet.get("channelId", ""), 0),
                )
                values[video.video_id] = video.model_dump(mode="json")
            for video_id in batch:
                await self.store.put("youtube-video:" + video_id, values.get(video_id, False))
        return [Video.model_validate(values[video_id]) for video_id in ids if values.get(video_id)]

    async def channel_sizes(self, ids: list[str]) -> dict[str, int]:
        """Retrieve public subscriber counts when the quota allows it."""
        if not ids:
            return {}
        try:
            rows = await self.items("channels", 1, part="statistics", id=",".join(ids))
        except (DailyCap, YouTubeUnavailable):
            return {}
        return {
            row["id"]: int(row["statistics"].get("subscriberCount", 0))
            for row in rows if row.get("statistics") and not row["statistics"].get("hiddenSubscriberCount")
        }
