"""Root environment and application settings."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class Provider:
    """Configuration for one model endpoint."""

    name: str
    model: str
    key: str
    base_url: str | None = None

    @property
    def enabled(self) -> bool:
        """Whether credentials, a model, and optional opt-in are present."""
        return bool(self.key and self.model and os.getenv(
            f"{self.name.upper()}_ENABLED", "false" if self.name == "openai" else "true"
        ).lower() == "true")


def providers() -> list[Provider]:
    """Build the configured provider chain."""
    endpoints = {
        "gemini": None,
        "groq": "https://api.groq.com/openai/v1",
        "nvidia": "https://integrate.api.nvidia.com/v1",
        "openai": None,
    }
    order = os.getenv("PROVIDER_ORDER", ",".join(endpoints))
    return [
        Provider(name, os.getenv(f"{name.upper()}_MODEL", "gpt-4o-mini" if name == "openai" else "").strip(),
                 os.getenv(f"{name.upper()}_API_KEY", "").strip(), endpoints[name])
        for name in dict.fromkeys(item.strip().lower() for item in order.split(","))
        if name in endpoints
    ]


WEIGHTS = {
    "relevance": .30, "recency": .15, "like_ratio": .20,
    "engagement": .15, "duration_fit": .10, "channel_signal": .10,
}
