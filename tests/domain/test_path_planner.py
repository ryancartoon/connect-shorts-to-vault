"""Tests: domain path planner.

Layer: domain (unit test).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from connected_shorts.domain.path_planner import plan_month_file_path
from connected_shorts.domain.schemas import KnowledgeNote, VideoMetadata


@pytest.fixture
def note() -> KnowledgeNote:
    return KnowledgeNote(
        source=VideoMetadata(
            platform="douyin",
            url="https://v.douyin.com/xxx",
            raw_url="https://v.douyin.com/xxx",
            video_id="vid123",
            title="Title",
            author="杨宁",
            published_at=datetime(2026, 6, 4),
        ),
        transcript="transcript",
        summary="summary",
        ingested_at=datetime(2026, 6, 7),
    )


def test_plan_with_published_at(note: KnowledgeNote, tmp_path: Path) -> None:
    path = plan_month_file_path(note, notes_root=tmp_path)
    assert path == tmp_path / "douyin_杨宁" / "2026-06.md"


def test_plan_without_published_at_fallback_to_ingested_at(
    note: KnowledgeNote, tmp_path: Path
) -> None:
    note.source.published_at = None
    path = plan_month_file_path(note, notes_root=tmp_path)
    assert path == tmp_path / "douyin_杨宁" / "2026-06.md"


def test_plan_unknown_author(tmp_path: Path) -> None:
    note = KnowledgeNote(
        source=VideoMetadata(
            platform="bilibili",
            url="https://bilibili.com/xxx",
            raw_url="https://bilibili.com/xxx",
            video_id="vid456",
            author=None,
            published_at=datetime(2026, 5, 1),
        ),
        transcript="t",
        summary="s",
        ingested_at=datetime(2026, 5, 1),
    )
    path = plan_month_file_path(note, notes_root=tmp_path)
    assert path == tmp_path / "bilibili_unknown" / "2026-05.md"
