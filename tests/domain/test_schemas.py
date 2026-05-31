"""Tests: domain schemas.

Layer: domain (unit test).
"""

from __future__ import annotations

from datetime import UTC, datetime

from connected_shorts.domain.schemas import (
    AudioFile,
    KnowledgeNote,
    RawDownload,
    Transcript,
    TranscriptSegment,
    VideoMetadata,
)


def test_video_metadata_minimal() -> None:
    """VideoMetadata can be created with minimum required fields."""
    meta = VideoMetadata(
        platform="douyin",
        url="https://v.douyin.com/example",
        raw_url="https://v.douyin.com/example?utm_source=test",
        video_id="12345",
    )
    assert meta.platform == "douyin"
    assert meta.title is None
    assert meta.tags == []


def test_video_metadata_full() -> None:
    meta = VideoMetadata(
        platform="bilibili",
        url="https://bilibili.com/video/BV123",
        raw_url="https://bilibili.com/video/BV123",
        video_id="BV123",
        title="Test Video",
        author="Test Author",
        duration_seconds=120,
        tags=["tech", "ai"],
    )
    assert meta.title == "Test Video"
    assert meta.duration_seconds == 120


def test_raw_download() -> None:
    meta = VideoMetadata(
        platform="douyin",
        url="https://v.douyin.com/example",
        raw_url="https://v.douyin.com/example",
        video_id="12345",
    )
    raw = RawDownload(
        metadata=meta,
        video_path="/tmp/video.mp4",  # noqa: S108
        work_dir="/tmp/work",  # noqa: S108
        downloader="douyin@v1.0",
    )
    assert raw.metadata.platform == "douyin"
    assert raw.downloader == "douyin@v1.0"


def test_audio_file() -> None:
    audio = AudioFile(
        path="/tmp/audio.m4a",  # noqa: S108
        format="m4a",
        sample_rate_hz=44100,
        duration_seconds=30.5,
    )
    assert audio.format == "m4a"
    assert audio.duration_seconds == 30.5


def test_transcript_with_segments() -> None:
    t = Transcript(
        text="hello world",
        language="en",
        provider="test",
        duration_seconds=5.0,
        segments=[
            TranscriptSegment(start_seconds=0.0, end_seconds=2.0, text="hello"),
            TranscriptSegment(start_seconds=2.0, end_seconds=5.0, text="world"),
        ],
    )
    assert len(t.segments) == 2
    assert t.segments[0].text == "hello"


def test_knowledge_note() -> None:
    source = VideoMetadata(
        platform="douyin",
        url="https://v.douyin.com/example",
        raw_url="https://v.douyin.com/example",
        video_id="12345",
        title="Test",
    )
    note = KnowledgeNote(
        source=source,
        transcript="...",
        summary="Summary text",
        key_points=["Point 1", "Point 2"],
        topics=["AI", "ML"],
        auto_tags=["tech"],
        ingested_at=datetime.now(UTC),
    )
    assert note.summary == "Summary text"
    assert note.topics == ["AI", "ML"]
