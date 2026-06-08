"""TikHub downloader adapter using the TikHub API Python SDK.

Layer: infra  |  Exports: TikHubDownloader.
Implements domain.protocols.Downloader.

Uses TikHub's hybrid_parsing.video_data endpoint to resolve video metadata
and download URLs, then downloads the video file via HTTP.

Requires CSHORTS_TIKHUB__API_KEY in env or profile secrets.env.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import structlog
from pydantic import HttpUrl, SecretStr
from tikhub import AsyncTikHub
from tikhub._errors import TikHubError
from tikhub._version import __version__ as _tikhub_version

from connected_shorts.config import DownloaderConfig
from connected_shorts.domain.ids import url_hash
from connected_shorts.domain.protocols import Downloader
from connected_shorts.domain.schemas import Platform, RawDownload, VideoMetadata
from connected_shorts.errors import DownloaderError
from connected_shorts.infra.process.retry import BackoffConfig, with_backoff

log = structlog.get_logger(__name__)

_MILLISECONDS_THRESHOLD = 10000  # durations above this are treated as milliseconds

# Platforms supported by TikHub — CN platforms only.
# Overseas platforms (TikTok / Instagram / Twitter / YouTube) intentionally
# excluded per project scope; add back to this set to re-enable.
_TIKHUB_DOMAINS: set[str] = {
    "douyin.com",
    "v.douyin.com",
    "bilibili.com",
    "b23.tv",
    "xiaohongshu.com",
    "xhslink.com",
    "kuaishou.com",
    "weibo.com",
}


def _extract_value(data: dict[str, Any], *paths: str) -> Any:
    """Try multiple dotted paths to extract a value from nested dicts."""
    for path in paths:
        current: Any = data
        for part in path.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                current = None
                break
        if current is not None:
            return current
    return None


def _extract_first_url(data: dict[str, Any], *paths: str) -> str | None:
    """Extract first string URL from nested data."""
    for path in paths:
        value = _extract_value(data, path)
        if isinstance(value, str) and value.startswith("http"):
            return value
        if isinstance(value, list) and value:
            first = value[0]
            if isinstance(first, str) and first.startswith("http"):
                return first
    return None


def _infer_platform(url: str) -> Platform:
    lowered = url.lower()
    # Order matters: more specific patterns (v.douyin.com, youtube.com/shorts)
    # must come before generic ones if they share substrings.
    rules: tuple[tuple[tuple[str, ...], Platform], ...] = (
        (("douyin.com", "v.douyin.com"), "douyin"),
        (("bilibili.com", "b23.tv"), "bilibili"),
        (("xiaohongshu.com", "xhslink.com"), "xiaohongshu"),
        (("kuaishou.com",), "kuaishou"),
        (("weibo.com",), "weibo"),
        # Preserved for backward compat with previously ingested data;
        # these domains are no longer routed to TikHub (see _TIKHUB_DOMAINS).
        (("tiktok.com",), "tiktok"),
        (("youtube.com/shorts", "youtu.be"), "youtube_shorts"),
    )
    for patterns, platform in rules:
        if any(p in lowered for p in patterns):
            return platform
    return "unknown"


def _parse_time(value: Any) -> datetime | None:
    if isinstance(value, int):
        return datetime.fromtimestamp(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
        # Try common timestamp formats
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y%m%d"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
    return None


class TikHubDownloader(Downloader):
    name = "tikhub"

    def __init__(
        self,
        downloader_cfg: DownloaderConfig | None = None,
        api_key: SecretStr | None = None,
    ) -> None:
        self._cfg = downloader_cfg
        self._api_key = api_key
        self._timeout = (downloader_cfg.timeout_seconds if downloader_cfg else None) or 120
        self._cache_dir = self._resolve_cache_dir()

    def _resolve_cache_dir(self) -> Path:
        if self._cfg and self._cfg.cache_dir:
            return Path(self._cfg.cache_dir).expanduser()
        return Path.home() / ".cache" / "connected-shorts" / "downloads"

    @property
    def _aliases_path(self) -> Path:
        return self._cache_dir / "aliases.json"

    def _cache_key(self, platform: str, video_id: str) -> str:
        return f"{platform}_{video_id}"

    def _read_aliases(self) -> dict[str, str]:
        if not self._aliases_path.exists():
            return {}
        try:
            data = json.loads(self._aliases_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, OSError):
            pass
        return {}

    def _write_alias(self, url: str, cache_key: str) -> None:
        aliases = self._read_aliases()
        aliases[url_hash(url)] = cache_key
        self._aliases_path.parent.mkdir(parents=True, exist_ok=True)
        self._aliases_path.write_text(
            json.dumps(aliases, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def _check_cache(self, url: str) -> RawDownload | None:
        """Check if video is already cached. Returns RawDownload if hit, else None."""
        aliases = self._read_aliases()
        cache_key = aliases.get(url_hash(url))

        if cache_key is None:
            # Fallback: try direct video_id extraction from URL
            platform = _infer_platform(url)
            video_id = self._extract_video_id_from_url(url)
            if video_id:
                cache_key = self._cache_key(platform, video_id)

        if cache_key is None:
            return None

        cache_path = self._cache_dir / cache_key
        video_file = next(cache_path.glob("video.*"), None)
        meta_file = cache_path / "metadata.json"

        if video_file is None or not meta_file.exists():
            return None

        try:
            meta_data = json.loads(meta_file.read_text(encoding="utf-8"))
            meta = VideoMetadata.model_validate(meta_data)
        except (json.JSONDecodeError, OSError):
            return None

        log.info(
            "tikhub.cache.hit",
            url=url,
            cache_key=cache_key,
            cache_path=str(cache_path),
        )
        return RawDownload(
            metadata=meta,
            video_path=video_file,
            work_dir=cache_path,
            downloader=f"tikhub@{self._detect_version()} (cached)",
        )

    def _save_cache(self, meta: VideoMetadata, video_path: Path, url: str) -> None:
        """Save downloaded video and metadata to cache."""
        cache_key = self._cache_key(meta.platform, meta.video_id)
        cache_path = self._cache_dir / cache_key
        cache_path.mkdir(parents=True, exist_ok=True)

        # Write alias so short URLs can be resolved next time
        self._write_alias(url, cache_key)

        # Save metadata
        meta_file = cache_path / "metadata.json"
        meta_file.write_text(
            meta.model_dump_json(indent=2, by_alias=True),
            encoding="utf-8",
        )

        log.info(
            "tikhub.cache.saved",
            platform=meta.platform,
            video_id=meta.video_id,
            cache_path=str(cache_path),
        )

    def can_handle(self, url: str) -> bool:
        lowered = url.lower()
        return any(domain in lowered for domain in _TIKHUB_DOMAINS)

    async def download(self, url: str, work_dir: Path) -> RawDownload:
        if not self._api_key:
            raise DownloaderError(
                code="TIKHUB_API_KEY_MISSING",
                message="TikHub API key not found. Set CSHORTS_TIKHUB__API_KEY environment variable or add it to secrets.env.",
                context={"url": url},
            )

        # Check cache first
        cached = self._check_cache(url)
        if cached is not None:
            return cached

        log.info("tikhub.download.start", url=url)

        raw_key = self._api_key.get_secret_value()
        try:
            async with AsyncTikHub(api_key=raw_key) as client:
                response = await client.hybrid_parsing.video_data(url=url)
        except TikHubError as exc:
            raise DownloaderError(
                code="TIKHUB_API_ERROR",
                message=f"TikHub API error: {exc}",
                context={
                    "url": url,
                    "error_type": type(exc).__name__,
                    "status_code": getattr(exc, "status_code", None),
                },
            ) from exc

        # TikHub returns {code, message, data, ...}
        data: dict[str, Any] = {}
        if isinstance(response, dict):
            data = response.get("data") or response
            if not isinstance(data, dict):
                data = {}
        else:
            data = {}

        video_url = self._extract_video_url(data)
        if not video_url:
            raise DownloaderError(
                code="TIKHUB_NO_VIDEO_URL",
                message="TikHub response did not contain a video download URL.",
                context={"url": url, "response_keys": list(data.keys())[:20]},
            )

        # Parse metadata first to determine cache location
        meta = self._parse_metadata(data, url, Path("/dev/null"))

        # Download video directly to cache directory
        cache_key = self._cache_key(meta.platform, meta.video_id)
        cache_path = self._cache_dir / cache_key
        cache_path.mkdir(parents=True, exist_ok=True)

        video_path = await self._download_video(video_url, cache_path)

        # Save metadata to cache
        self._save_cache(meta, video_path, url)

        log.info(
            "tikhub.download.complete",
            url=url,
            video_id=meta.video_id,
            platform=meta.platform,
            video_path=str(video_path),
        )

        return RawDownload(
            metadata=meta,
            video_path=video_path,
            work_dir=cache_path,
            downloader=f"tikhub@{self._detect_version()}",
        )

    def _extract_video_url(self, data: dict[str, Any]) -> str | None:
        """Extract video download URL from TikHub response data."""
        # Try common field paths for video URL
        return _extract_first_url(
            data,
            "video_url",
            "download_url",
            "play_url",
            "url",
            "video.play_addr.url_list",
            "video.play_addr",
            "item.video.playAddr",
            "aweme_detail.video.play_addr.url_list",
            "data.video_url",
            "data.download_url",
        )

    async def _download_video(self, video_url: str, out_dir: Path) -> Path:
        """Download video from URL to out_dir with streaming + retry."""
        ext = self._guess_extension(video_url)
        video_path = out_dir / f"video{ext}"
        timeout = httpx.Timeout(self._timeout, connect=30.0)

        async def _do_download() -> Path:
            existing_size = video_path.stat().st_size if video_path.exists() else 0
            headers: dict[str, str] = {}
            mode = "wb"

            if existing_size > 0:
                headers["Range"] = f"bytes={existing_size}-"
                mode = "ab"
                log.info(
                    "tikhub.video.download.resume",
                    url=video_url,
                    path=str(video_path),
                    resume_from=existing_size,
                )

            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as http:
                log.info("tikhub.video.download.start", url=video_url, path=str(video_path))
                async with http.stream("GET", video_url, headers=headers) as response:
                    http_partial_content = 206
                    http_ok = 200
                    if existing_size > 0 and response.status_code == http_partial_content:
                        log.info(
                            "tikhub.video.download.resuming",
                            url=video_url,
                            resume_from=existing_size,
                        )
                    elif existing_size > 0 and response.status_code == http_ok:
                        log.warning(
                            "tikhub.video.download.range_ignored",
                            url=video_url,
                            message="Server ignored Range header, restarting download",
                        )
                        existing_size = 0
                        mode = "wb"
                        with video_path.open("wb") as f:
                            pass  # truncate
                    response.raise_for_status()
                    with video_path.open(mode) as f:
                        async for chunk in response.aiter_bytes():
                            f.write(chunk)
            return video_path

        retry_cfg = BackoffConfig(
            max_attempts=(self._cfg.retry.max_attempts if self._cfg else 3),
            base_seconds=(self._cfg.retry.backoff_seconds if self._cfg else 2.0),
        )

        try:
            return await with_backoff(
                _do_download,
                should_retry=lambda exc: isinstance(exc, httpx.RequestError),
                config=retry_cfg,
            )
        except httpx.HTTPStatusError as exc:
            raise DownloaderError(
                code="TIKHUB_VIDEO_DOWNLOAD_HTTP_ERROR",
                message=f"HTTP error downloading video: {exc.response.status_code}",
                context={"url": video_url, "status_code": exc.response.status_code},
            ) from exc
        except httpx.RequestError as exc:
            raise DownloaderError(
                code="TIKHUB_VIDEO_DOWNLOAD_ERROR",
                message=f"Network error downloading video after retries: {exc}",
                context={"url": video_url, "error": str(exc)},
            ) from exc

    @staticmethod
    def _guess_extension(url: str) -> str:
        """Guess file extension from URL or default to .mp4."""
        # Strip query params
        clean = url.split("?", 1)[0]
        if ".mp4" in clean.lower():
            return ".mp4"
        if ".webm" in clean.lower():
            return ".webm"
        if ".mov" in clean.lower():
            return ".mov"
        return ".mp4"

    def _parse_metadata(
        self, data: dict[str, Any], raw_url: str, video_path: Path
    ) -> VideoMetadata:
        """Parse TikHub response into VideoMetadata."""
        platform = _infer_platform(raw_url)

        # Try to extract video ID
        video_id = (
            _extract_value(data, "video_id", "aweme_id", "itemId", "item_id", "id", "note_id")
            or self._extract_video_id_from_url(raw_url)
            or "unknown"
        )

        # Author info
        author_raw = _extract_value(data, "author", "user", "owner")
        author: str | None = None
        author_id: str | None = None
        if isinstance(author_raw, str):
            author = author_raw
        elif isinstance(author_raw, dict):
            author = _extract_value(author_raw, "nickname", "name", "display_name", "screen_name")
            author_id = _extract_value(author_raw, "uid", "id", "sec_uid", "unique_id", "user_id")

        # Duration
        duration_val = _extract_value(data, "duration", "video.duration", "item.video.duration")
        duration_seconds: int | None = None
        if isinstance(duration_val, (int, float)):
            # TikHub may return milliseconds for some platforms
            duration_seconds = (
                int(duration_val)
                if duration_val < _MILLISECONDS_THRESHOLD
                else int(duration_val / 1000)
            )

        # Title / description
        title = _extract_value(data, "title", "desc", "description", "text", "content")
        if isinstance(title, str):
            title = title.strip() or None

        # Cover URL
        cover_url = _extract_first_url(
            data,
            "cover_url",
            "cover",
            "thumbnail",
            "video.cover.url_list",
            "item.video.cover",
            "aweme_detail.video.cover.url_list",
        )

        # Tags — extract from title, desc, and explicit tag fields
        tags: list[str] = []
        desc_text = _extract_value(data, "desc", "description", "text", "content")
        text_pool = f"{title or ''} {desc_text or ''}"
        tags = re.findall(r"#([^\s#]+)", text_pool)
        # Also try explicit tags field
        raw_tags = _extract_value(data, "tags", "hashtags", "text_extra")
        if isinstance(raw_tags, list):
            for t in raw_tags:
                if isinstance(t, str):
                    tags.append(t)
                elif isinstance(t, dict):
                    tag_name = t.get("name") or t.get("hashtag_name")
                    if isinstance(tag_name, str):
                        tags.append(tag_name)
        tags = list(dict.fromkeys(tags))  # dedup while preserving order

        # Published time
        create_time = _extract_value(
            data, "create_time", "publish_time", "published_at", "timestamp"
        )
        published_at = _parse_time(create_time)

        return VideoMetadata(
            platform=platform,
            url=HttpUrl(raw_url),
            raw_url=raw_url,
            video_id=str(video_id),
            title=title,
            author=author,
            author_id=str(author_id) if author_id else None,
            published_at=published_at,
            duration_seconds=duration_seconds,
            description=title,
            tags=tags,
            cover_url=HttpUrl(cover_url) if cover_url else None,
            extra=data,
        )

    @staticmethod
    def _extract_video_id_from_url(url: str) -> str | None:
        patterns = [
            r"/video/(\d+)",
            r"/note/(\d+)",
            r"/t/(\w+)",
            r"/(\d{19})",
            r"itemId=(\d+)",
        ]
        for pattern in patterns:
            m = re.search(pattern, url)
            if m:
                return m.group(1)
        return None

    def _detect_version(self) -> str:
        try:
            return _tikhub_version
        except Exception:
            return "unknown"
