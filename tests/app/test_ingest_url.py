"""Tests: app/ingest_url use case with fakes.

Layer: app (unit test using fake infra).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr

from connected_shorts.config import AsrConfig, Config, OutputConfig
from connected_shorts.domain.schemas import (
    AudioFile,
    RawDownload,
    Transcript,
    VideoMetadata,
)
from connected_shorts.infra.downloaders.router import Router


class FakeDownloader:
    """Fake downloader for testing."""

    name = "fake"

    def can_handle(self, url: str) -> bool:
        return True

    async def download(self, url: str, work_dir: Path) -> RawDownload:
        meta = VideoMetadata(
            platform="douyin",
            url="https://example.com/test",
            raw_url=url,
            video_id="test123",
            title="Test Video",
        )
        video_path = work_dir / "fake_video.mp4"
        video_path.write_text("fake video content")
        return RawDownload(
            metadata=meta,
            video_path=video_path,
            work_dir=work_dir,
            downloader="fake@1.0",
        )


class FakeAudioExtractor:
    """Fake audio extractor that creates a dummy audio file."""

    async def extract(self, video_path: Path, out_dir: Path) -> AudioFile:
        out_dir.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240
        audio_path = out_dir / "audio.m4a"
        audio_path.write_text("fake audio")
        return AudioFile(
            path=audio_path,
            format="m4a",
            sample_rate_hz=44100,
            duration_seconds=30.0,
        )


class FakeAsr:
    """Fake ASR provider that returns a fixed transcript."""

    name = "fake_asr"

    async def transcribe(
        self,
        audio: AudioFile,
        *,
        language: str | None = None,
        prompt: str | None = None,
    ) -> Transcript:
        return Transcript(
            text="fake transcript",
            language="zh",
            provider="fake_asr",
            duration_seconds=audio.duration_seconds,
        )


def _make_config(tmp_path: Path) -> Config:
    return Config(
        output=OutputConfig(dir=tmp_path / "output"),
        asr=AsrConfig(
            provider="dashscope_qwen", model="qwen3-asr-flash", api_key=SecretStr("sk-test")
        ),
        work_dir=tmp_path / "work",
    )


@pytest.mark.asyncio
async def test_ingest_url_with_fake_downloader(tmp_path: Path) -> None:
    """Test that ingest_url works with a fake downloader."""
    from connected_shorts.app.ingest_url import ingest_url

    cfg = _make_config(tmp_path)
    router = Router([FakeDownloader()])

    result = await ingest_url(
        "https://example.com/test",
        config=cfg,
        router=router,
        audio_extractor=FakeAudioExtractor(),
        asr_provider=FakeAsr(),
    )
    assert result["ok"] is True
    assert "metadata" in result
    assert result["transcript"] is not None
    assert result["downloader"] == "fake@1.0"


@pytest.mark.asyncio
async def test_ingest_url_no_asr(tmp_path: Path) -> None:
    """Test that --no-asr skips ASR."""
    from connected_shorts.app.ingest_url import ingest_url

    cfg = _make_config(tmp_path)
    router = Router([FakeDownloader()])

    result = await ingest_url(
        "https://example.com/test",
        config=cfg,
        no_asr=True,
        router=router,
        audio_extractor=FakeAudioExtractor(),
    )
    assert result["ok"] is True
    assert result["transcript"] is None
