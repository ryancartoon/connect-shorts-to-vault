"""yt-dlp downloader adapter — generic fallback for Bilibili, YouTube Shorts, etc.

Layer: infra  |  Exports: YtDlpDownloader.
Implements domain.protocols.Downloader.
"""

from __future__ import annotations

import importlib.metadata as md
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import HttpUrl

from connected_shorts.config import DownloaderConfig
from connected_shorts.domain.protocols import Downloader
from connected_shorts.domain.schemas import Platform, RawDownload, VideoMetadata
from connected_shorts.errors import DownloaderError
from connected_shorts.infra.downloaders.base import DownloaderBase
from connected_shorts.infra.process.runner import run_command


class YtDlpDownloader(DownloaderBase, Downloader):
    name = "ytdlp"

    def __init__(self, cfg: DownloaderConfig | None = None) -> None:
        super().__init__("yt-dlp", cfg)

    def can_handle(self, url: str) -> bool:
        # yt-dlp is the universal fallback; claim everything
        return True

    async def download(self, url: str, work_dir: Path) -> RawDownload:
        out_dir = work_dir / "ytdlp"
        out_dir.mkdir(parents=True, exist_ok=True)

        extra: list[str] = []
        if self._cfg and self._cfg.extra_args:
            extra = list(self._cfg.extra_args)

        video_path = out_dir / "video"

        cmd = self._build_cmd(
            "--no-playlist",
            "-f",
            "best[height<=1080]/best",
            "--write-info-json",
            "--output",
            str(video_path),
            *extra,
            url,
        )
        timeout = (self._cfg.timeout_seconds if self._cfg else None) or 180

        result = await run_command(cmd, cwd=out_dir, timeout_seconds=float(timeout))

        # Find the actual video file (yt-dlp adds extension)
        video_files = sorted(out_dir.glob("video.*"))
        video_files = [v for v in video_files if v.suffix != ".json"]
        if not video_files:
            raise DownloaderError(
                code="DOWNLOAD_NO_VIDEO",
                message="yt-dlp completed but no video file found.",
                context={"stdout": result["stdout"][:2000], "stderr": result["stderr"][:2000]},
            )

        video_path = video_files[0]
        meta = self._parse_info_json(out_dir, url, video_path)

        return RawDownload(
            metadata=meta,
            video_path=video_path,
            work_dir=out_dir,
            downloader=f"ytdlp@{self._detect_version()}",
        )

    def _parse_info_json(self, out_dir: Path, raw_url: str, video_path: Path) -> VideoMetadata:
        info_files = sorted(out_dir.glob("video.info.json"))
        data: dict[str, Any] = {}
        if info_files:
            try:
                data = json.loads(info_files[0].read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                data = {}

        platform: Platform = self._infer_platform(raw_url)
        return VideoMetadata(
            platform=platform,
            url=HttpUrl(raw_url),
            raw_url=raw_url,
            video_id=data.get("id") or "unknown",
            title=data.get("title") or None,
            author=data.get("uploader") or None,
            author_id=data.get("uploader_id") or None,
            published_at=self._parse_time(data.get("upload_date")),
            duration_seconds=data.get("duration") or None,
            description=data.get("description") or None,
            tags=data.get("tags") or [],
            cover_url=data.get("thumbnail") or None,
            extra=data,
        )

    @staticmethod
    def _infer_platform(url: str) -> Platform:
        lowered = url.lower()
        if "bilibili.com" in lowered or "b23.tv" in lowered:
            return "bilibili"
        if "youtube.com/shorts" in lowered or "youtu.be" in lowered:
            return "youtube_shorts"
        if "tiktok.com" in lowered:
            return "tiktok"
        if "xiaohongshu.com" in lowered or "xhslink.com" in lowered:
            return "xiaohongshu"
        return "unknown"

    @staticmethod
    def _parse_time(value: Any) -> datetime | None:
        if isinstance(value, int):
            return datetime.fromtimestamp(value)
        if isinstance(value, str):
            # yt-dlp gives "20240101" for upload_date sometimes
            if re.fullmatch(r"\d{8}", value):
                return datetime.strptime(value, "%Y%m%d")
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                return None
        return None

    def _detect_version(self) -> str:
        try:
            return md.version("yt-dlp")
        except Exception:
            return "unknown"
