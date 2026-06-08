"""Unit tests for TikHubDownloader.

Layer: infra  |  Uses mocking for TikHub SDK and httpx.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import SecretStr

from connected_shorts.config import DownloaderConfig
from connected_shorts.domain.schemas import RawDownload
from connected_shorts.errors import DownloaderError
from connected_shorts.infra.downloaders.tikhub import TikHubDownloader


class TestTikHubDownloaderCanHandle:
    def test_handles_xiaohongshu(self) -> None:
        d = TikHubDownloader()
        assert d.can_handle("https://www.xiaohongshu.com/explore/abc123")
        assert d.can_handle("https://xhslink.com/a/bc")

    def test_handles_bilibili(self) -> None:
        d = TikHubDownloader()
        assert d.can_handle("https://www.bilibili.com/video/BV1xx411c7mD")
        assert d.can_handle("https://b23.tv/abc123")

    def test_handles_kuaishou(self) -> None:
        d = TikHubDownloader()
        assert d.can_handle("https://www.kuaishou.com/short-video/abc123")

    def test_handles_weibo(self) -> None:
        d = TikHubDownloader()
        assert d.can_handle("https://weibo.com/tv/show/abc123")

    def test_handles_douyin(self) -> None:
        # TikHub is now the default for douyin too
        d = TikHubDownloader()
        assert d.can_handle("https://v.douyin.com/abc123")

    def test_rejects_overseas_platforms(self) -> None:
        # Project scope: CN platforms only. Overseas platforms are rejected
        # even though TikHub itself supports them.
        d = TikHubDownloader()
        assert not d.can_handle("https://www.tiktok.com/@user/video/123456")
        assert not d.can_handle("https://www.instagram.com/reel/abc123")
        assert not d.can_handle("https://twitter.com/user/status/123456")
        assert not d.can_handle("https://x.com/user/status/123456")
        assert not d.can_handle("https://www.youtube.com/shorts/abc123")
        assert not d.can_handle("https://youtu.be/abc123")

    def test_rejects_unknown(self) -> None:
        d = TikHubDownloader()
        assert not d.can_handle("https://example.com/video/123")


class _AsyncBytesIter:
    """Async iterator that yields bytes chunks, used to mock aiter_bytes()."""

    def __init__(self, *chunks: bytes) -> None:
        self._chunks = list(chunks)

    def __aiter__(self) -> _AsyncBytesIter:
        return self

    async def __anext__(self) -> bytes:
        try:
            return self._chunks.pop(0)
        except IndexError:
            raise StopAsyncIteration from None


class TestTikHubDownloaderDownload:
    @pytest.fixture
    def downloader(self, tmp_path: Path) -> TikHubDownloader:
        return TikHubDownloader(
            DownloaderConfig(cache_dir=tmp_path / "cache"),
            api_key=SecretStr("test-key"),
        )

    @pytest.mark.asyncio
    async def test_download_no_api_key(self, tmp_path: Path) -> None:
        downloader = TikHubDownloader(api_key=None)
        with pytest.raises(DownloaderError) as exc_info:
            await downloader.download("https://www.tiktok.com/@user/video/123", tmp_path)
        assert exc_info.value.info.code == "TIKHUB_API_KEY_MISSING"

    @pytest.mark.asyncio
    async def test_download_success(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        mock_response_data: dict[str, Any] = {
            "code": 200,
            "data": {
                "video_id": "vid123",
                "title": "Test Video",
                "desc": "A test video #fun",
                "author": {"nickname": "TestAuthor", "uid": "uid123"},
                "duration": 15,
                "cover_url": "https://example.com/cover.jpg",
                "video_url": "https://example.com/video.mp4",
            },
        }

        # Mock AsyncTikHub client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(return_value=mock_response_data)

        # Mock httpx download
        mock_http_response = AsyncMock()
        mock_http_response.__aenter__ = AsyncMock(return_value=mock_http_response)
        mock_http_response.__aexit__ = AsyncMock(return_value=None)
        mock_http_response.raise_for_status = MagicMock()
        mock_http_response.aiter_bytes = MagicMock(return_value=_AsyncBytesIter(b"fake video bytes"))

        with (
            patch(
                "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
                return_value=mock_client,
            ) as mock_tikhub_class,
            patch(
                "connected_shorts.infra.downloaders.tikhub.httpx.AsyncClient",
            ) as mock_http_class,
        ):
            mock_http_instance = AsyncMock()
            mock_http_instance.stream = MagicMock(return_value=mock_http_response)
            mock_http_instance.__aenter__ = AsyncMock(return_value=mock_http_instance)
            mock_http_instance.__aexit__ = AsyncMock(return_value=None)
            mock_http_class.return_value = mock_http_instance

            result = await downloader.download("https://www.tiktok.com/@user/video/123", tmp_path)

            # Verify TikHub client was called
            mock_tikhub_class.assert_called_once_with(api_key="test-key")
            mock_client.hybrid_parsing.video_data.assert_awaited_once_with(
                url="https://www.tiktok.com/@user/video/123"
            )

            # Verify result
            assert isinstance(result, RawDownload)
            assert result.metadata.video_id == "vid123"
            assert result.metadata.title == "Test Video"
            assert result.metadata.author == "TestAuthor"
            assert result.metadata.author_id == "uid123"
            assert result.metadata.duration_seconds == 15
            assert result.metadata.platform == "tiktok"
            assert result.metadata.tags == ["fun"]
            assert result.downloader.startswith("tikhub@")
            assert result.video_path.exists()
            assert result.video_path.read_bytes() == b"fake video bytes"

    @pytest.mark.asyncio
    async def test_download_no_video_url(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        mock_response_data = {
            "code": 200,
            "data": {
                "title": "No video",
                "author": "Someone",
            },
        }

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(return_value=mock_response_data)

        with patch(
            "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
            return_value=mock_client,
        ):
            with pytest.raises(DownloaderError) as exc_info:
                await downloader.download("https://www.tiktok.com/@user/video/123", tmp_path)
            assert exc_info.value.info.code == "TIKHUB_NO_VIDEO_URL"

    @pytest.mark.asyncio
    async def test_download_api_error(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        from tikhub._errors import TikHubAuthError

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(
            side_effect=TikHubAuthError(
                "Unauthorized",
                status_code=401,
                method="GET",
                url="https://api.tikhub.io/api/v1/hybrid/video_data",
            )
        )

        with patch(
            "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
            return_value=mock_client,
        ):
            with pytest.raises(DownloaderError) as exc_info:
                await downloader.download("https://www.tiktok.com/@user/video/123", tmp_path)
            assert exc_info.value.info.code == "TIKHUB_API_ERROR"
            assert exc_info.value.info.context["status_code"] == 401

    @pytest.mark.asyncio
    async def test_download_http_error(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        import httpx

        mock_response_data = {
            "code": 200,
            "data": {
                "video_url": "https://example.com/video.mp4",
            },
        }

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(return_value=mock_response_data)

        mock_http_response = AsyncMock()
        mock_http_response.__aenter__ = AsyncMock(return_value=mock_http_response)
        mock_http_response.__aexit__ = AsyncMock(return_value=None)
        mock_http_response.raise_for_status = MagicMock(
            side_effect=httpx.HTTPStatusError(
                "Not Found",
                request=MagicMock(),
                response=MagicMock(status_code=404),
            )
        )
        mock_http_response.aiter_bytes = MagicMock(return_value=_AsyncBytesIter())

        with (
            patch(
                "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
                return_value=mock_client,
            ),
            patch(
                "connected_shorts.infra.downloaders.tikhub.httpx.AsyncClient",
            ) as mock_http_class,
        ):
            mock_http_instance = AsyncMock()
            mock_http_instance.stream = MagicMock(return_value=mock_http_response)
            mock_http_instance.__aenter__ = AsyncMock(return_value=mock_http_instance)
            mock_http_instance.__aexit__ = AsyncMock(return_value=None)
            mock_http_class.return_value = mock_http_instance

            with pytest.raises(DownloaderError) as exc_info:
                await downloader.download("https://www.tiktok.com/@user/video/123", tmp_path)
            assert exc_info.value.info.code == "TIKHUB_VIDEO_DOWNLOAD_HTTP_ERROR"

    @pytest.mark.asyncio
    async def test_download_millisecond_duration(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        mock_response_data = {
            "code": 200,
            "data": {
                "video_id": "vid456",
                "duration": 15000,  # milliseconds
                "video_url": "https://example.com/video.mp4",
            },
        }

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(return_value=mock_response_data)

        mock_http_response = AsyncMock()
        mock_http_response.__aenter__ = AsyncMock(return_value=mock_http_response)
        mock_http_response.__aexit__ = AsyncMock(return_value=None)
        mock_http_response.raise_for_status = MagicMock()
        mock_http_response.aiter_bytes = MagicMock(return_value=_AsyncBytesIter(b"fake"))

        with (
            patch(
                "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
                return_value=mock_client,
            ),
            patch(
                "connected_shorts.infra.downloaders.tikhub.httpx.AsyncClient",
            ) as mock_http_class,
        ):
            mock_http_instance = AsyncMock()
            mock_http_instance.stream = MagicMock(return_value=mock_http_response)
            mock_http_instance.__aenter__ = AsyncMock(return_value=mock_http_instance)
            mock_http_instance.__aexit__ = AsyncMock(return_value=None)
            mock_http_class.return_value = mock_http_instance

            result = await downloader.download("https://www.tiktok.com/@user/video/456", tmp_path)

            assert result.metadata.duration_seconds == 15

    @pytest.mark.asyncio
    async def test_download_nested_data_response(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        # Some TikHub responses may not wrap in 'data' key
        mock_response_data = {
            "video_id": "vid789",
            "title": "Direct",
            "video_url": "https://example.com/video.mp4",
        }

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(return_value=mock_response_data)

        mock_http_response = AsyncMock()
        mock_http_response.__aenter__ = AsyncMock(return_value=mock_http_response)
        mock_http_response.__aexit__ = AsyncMock(return_value=None)
        mock_http_response.raise_for_status = MagicMock()
        mock_http_response.aiter_bytes = MagicMock(return_value=_AsyncBytesIter(b"fake"))

        with (
            patch(
                "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
                return_value=mock_client,
            ),
            patch(
                "connected_shorts.infra.downloaders.tikhub.httpx.AsyncClient",
            ) as mock_http_class,
        ):
            mock_http_instance = AsyncMock()
            mock_http_instance.stream = MagicMock(return_value=mock_http_response)
            mock_http_instance.__aenter__ = AsyncMock(return_value=mock_http_instance)
            mock_http_instance.__aexit__ = AsyncMock(return_value=None)
            mock_http_class.return_value = mock_http_instance

            result = await downloader.download("https://www.tiktok.com/@user/video/789", tmp_path)

            assert result.metadata.video_id == "vid789"
            assert result.metadata.title == "Direct"

    @pytest.mark.asyncio
    async def test_download_resume_with_range(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        """Test that partial download resumes via Range header."""
        mock_response_data = {
            "code": 200,
            "data": {
                "video_id": "vid_resume",
                "video_url": "https://example.com/video.mp4",
            },
        }

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(return_value=mock_response_data)

        partial = b"partial_"
        cache_path = tmp_path / "cache" / "tiktok_vid_resume"
        cache_path.mkdir(parents=True)
        video_path = cache_path / "video.mp4"
        video_path.write_bytes(partial)

        mock_http_response = AsyncMock()
        mock_http_response.__aenter__ = AsyncMock(return_value=mock_http_response)
        mock_http_response.__aexit__ = AsyncMock(return_value=None)
        mock_http_response.status_code = 206
        mock_http_response.raise_for_status = MagicMock()
        mock_http_response.aiter_bytes = MagicMock(return_value=_AsyncBytesIter(b"complete"))

        with (
            patch(
                "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
                return_value=mock_client,
            ),
            patch(
                "connected_shorts.infra.downloaders.tikhub.httpx.AsyncClient",
            ) as mock_http_class,
        ):
            mock_http_instance = AsyncMock()
            mock_http_instance.stream = MagicMock(return_value=mock_http_response)
            mock_http_instance.__aenter__ = AsyncMock(return_value=mock_http_instance)
            mock_http_instance.__aexit__ = AsyncMock(return_value=None)
            mock_http_class.return_value = mock_http_instance

            result = await downloader.download(
                "https://www.tiktok.com/@user/video/resume", tmp_path
            )

            assert result.video_path.read_bytes() == b"partial_complete"
            _args, kwargs = mock_http_instance.stream.call_args
            assert kwargs.get("headers", {}).get("Range") == f"bytes={len(partial)}-"

    @pytest.mark.asyncio
    async def test_download_restart_when_range_ignored(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        """Test that download restarts from 0 when server ignores Range."""
        mock_response_data = {
            "code": 200,
            "data": {
                "video_id": "vid_restart",
                "video_url": "https://example.com/video.mp4",
            },
        }

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(return_value=mock_response_data)

        cache_path = tmp_path / "cache" / "tiktok_vid_restart"
        cache_path.mkdir(parents=True)
        video_path = cache_path / "video.mp4"
        video_path.write_bytes(b"old_partial_")

        mock_http_response = AsyncMock()
        mock_http_response.__aenter__ = AsyncMock(return_value=mock_http_response)
        mock_http_response.__aexit__ = AsyncMock(return_value=None)
        mock_http_response.status_code = 200
        mock_http_response.raise_for_status = MagicMock()
        mock_http_response.aiter_bytes = MagicMock(return_value=_AsyncBytesIter(b"new_complete"))

        with (
            patch(
                "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
                return_value=mock_client,
            ),
            patch(
                "connected_shorts.infra.downloaders.tikhub.httpx.AsyncClient",
            ) as mock_http_class,
        ):
            mock_http_instance = AsyncMock()
            mock_http_instance.stream = MagicMock(return_value=mock_http_response)
            mock_http_instance.__aenter__ = AsyncMock(return_value=mock_http_instance)
            mock_http_instance.__aexit__ = AsyncMock(return_value=None)
            mock_http_class.return_value = mock_http_instance

            result = await downloader.download(
                "https://www.tiktok.com/@user/video/restart", tmp_path
            )

            assert result.video_path.read_bytes() == b"new_complete"


class TestTikHubDownloaderContract:
    """Contract tests for TikHubDownloader."""

    @pytest.fixture
    def downloader(self, tmp_path: Path) -> TikHubDownloader:
        return TikHubDownloader(
            DownloaderConfig(cache_dir=tmp_path / "cache"),
            api_key=SecretStr("test-key"),
        )

    def test_name_is_set(self, downloader: TikHubDownloader) -> None:
        assert downloader.name == "tikhub"

    def test_can_handle_returns_bool(self, downloader: TikHubDownloader) -> None:
        result = downloader.can_handle("https://www.tiktok.com/@user/video/123")
        assert isinstance(result, bool)

    @pytest.mark.asyncio
    async def test_download_returns_raw_download(
        self,
        downloader: TikHubDownloader,
        tmp_path: Path,
    ) -> None:
        mock_response_data = {
            "code": 200,
            "data": {
                "video_id": "vid123",
                "video_url": "https://example.com/video.mp4",
            },
        }

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.hybrid_parsing.video_data = AsyncMock(return_value=mock_response_data)

        mock_http_response = AsyncMock()
        mock_http_response.__aenter__ = AsyncMock(return_value=mock_http_response)
        mock_http_response.__aexit__ = AsyncMock(return_value=None)
        mock_http_response.raise_for_status = MagicMock()
        mock_http_response.aiter_bytes = MagicMock(return_value=_AsyncBytesIter(b"fake"))

        with (
            patch(
                "connected_shorts.infra.downloaders.tikhub.AsyncTikHub",
                return_value=mock_client,
            ),
            patch(
                "connected_shorts.infra.downloaders.tikhub.httpx.AsyncClient",
            ) as mock_http_class,
        ):
            mock_http_instance = AsyncMock()
            mock_http_instance.stream = MagicMock(return_value=mock_http_response)
            mock_http_instance.__aenter__ = AsyncMock(return_value=mock_http_instance)
            mock_http_instance.__aexit__ = AsyncMock(return_value=None)
            mock_http_class.return_value = mock_http_instance

            result = await downloader.download("https://www.tiktok.com/@user/video/123", tmp_path)
            assert isinstance(result, RawDownload)
            assert result.metadata is not None
            assert result.video_path is not None
            assert result.downloader is not None
