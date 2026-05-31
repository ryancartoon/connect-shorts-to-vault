"""Contract test: Downloader implementations.

Layer: infra (unit test with fakes; real binaries marked @pytest.mark.integration).
Every downloader adapter must pass these checks.
"""

from __future__ import annotations

from pathlib import Path

import pytest


class DownloaderContract:
    """Mixin for testing any Downloader implementation."""

    @property
    def downloader(self):
        raise NotImplementedError

    @property
    def sample_url(self) -> str:
        raise NotImplementedError

    def test_name_is_set(self) -> None:
        assert self.downloader.name, "Downloader must have a non-empty name"

    def test_can_handle_returns_bool(self) -> None:
        result = self.downloader.can_handle(self.sample_url)
        assert isinstance(result, bool)

    @pytest.mark.asyncio
    async def test_download_returns_raw_download(self, tmp_path: Path) -> None:
        from connected_shorts.domain.schemas import RawDownload

        result = await self.downloader.download(self.sample_url, tmp_path)
        assert isinstance(result, RawDownload)
        assert result.metadata is not None
        assert result.video_path is not None
        assert result.downloader is not None


# ---------------------------------------------------------------------------
# Real integration test (skipped by default)
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestRealDownloaderContract:
    """Run with: uv run pytest -m integration tests/infra/"""

    @pytest.fixture
    def ytdlp_downloader(self) -> object:
        from connected_shorts.infra.downloaders.ytdlp import YtDlpDownloader

        return YtDlpDownloader()

    @pytest.mark.asyncio
    async def test_ytdlp_basic_download(self, tmp_path: Path) -> None:
        ytdlp = self.ytdlp_downloader()
        assert ytdlp.name == "ytdlp"
        # This test requires yt-dlp on PATH
        url = "https://www.youtube.com/shorts/test"
        from connected_shorts.errors import DownloaderError

        with pytest.raises(DownloaderError):
            await ytdlp.download(url, tmp_path)
