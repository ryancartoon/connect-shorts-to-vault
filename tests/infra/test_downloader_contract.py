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
