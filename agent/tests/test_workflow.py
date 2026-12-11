"""Verify deterministic scoring and the graph's fallback and threshold."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.llm.service import ModelChain, RunModels
from app.workflow import run_search, score
from app.youtube import Video


async def test_graph_falls_back_and_broadens(monkeypatch) -> None:
    monkeypatch.setenv("SCORE_THRESHOLD", "1")
    video = Video(video_id="test", title="Go Concurrency", channel="Demo", url="https://example.test",
                  published_at=datetime.now(UTC), duration_seconds=600, views=100, likes=10, thumbnail_url="")
    youtube = SimpleNamespace(search=AsyncMock(return_value=[video]))
    result = await run_search("beginner Go concurrency", youtube, RunModels(ModelChain([], None)))
    assert result.best_video == video
    assert not result.llm_used
    assert result.scores == score(video, "beginner Go concurrency")
    assert 0 <= result.scores.total <= 1
    assert youtube.search.await_count == 2
    assert "No strong match found; this is the closest option." in result.warnings
    assert [step.node for step in result.trace] == [
        "rewrite_query", "search_youtube", "filter_candidates", "search_youtube",
        "filter_candidates", "score_candidates", "select_best", "weak_match", "respond",
    ]
    assert "Pass 2" in result.trace[3].detail
    assert "1 used keyword relevance" in result.trace[5].detail
