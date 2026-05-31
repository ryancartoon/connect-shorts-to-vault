"""Douyin downloader adapter wrapping jiji262/douyin-downloader CLI.

Layer: infra  |  Exports: DouyinDownloader.
Implements domain.protocols.Downloader.

Expected CLI behavior (jiji262/douyin-downloader):
  $ python run.py -c config.yml -u <url> -t 8 -p <dir>
Produces video files + JSON metadata in out_dir; we parse the metadata JSON.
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
from connected_shorts.domain.schemas import RawDownload, VideoMetadata
from connected_shorts.errors import DownloaderError
from connected_shorts.infra.downloaders.base import DownloaderBase
from connected_shorts.infra.process.runner import run_command


class DouyinDownloader(DownloaderBase, Downloader):
    name = "douyin"

    def __init__(self, cfg: DownloaderConfig | None = None) -> None:
        super().__init__("douyin-dl", cfg)

    def can_handle(self, url: str) -> bool:
        return "douyin.com" in url or "v.douyin.com" in url

    async def download(self, url: str, work_dir: Path) -> RawDownload:
        out_dir = work_dir / "douyin"
        out_dir.mkdir(parents=True, exist_ok=True)

        project_dir = (
            Path(self._cfg.vendor_dir).expanduser()  # noqa: ASYNC240
            if self._cfg and self._cfg.vendor_dir
            else None
        )

        cmd = [
            str(self.bin),
            "run.py",
            "-c",
            "config.yml",
            "-u",
            url,
            "-t",
            "8",
            "-p",
            str(out_dir),
            "--verbose",
        ]
        timeout = (self._cfg.timeout_seconds if self._cfg else None) or 120

        result = await run_command(cmd, cwd=project_dir, timeout_seconds=float(timeout))
        stdout = result["stdout"]
        stderr = result["stderr"]

        # jiji262 writes metadata JSON and video files into out_dir.
        # We look for the first .mp4 / .webm and the first .json metadata file.
        video_files = sorted(out_dir.rglob("*.mp4")) + sorted(out_dir.rglob("*.webm"))
        if not video_files:
            raise DownloaderError(
                code="DOWNLOAD_NO_VIDEO",
                message="douyin-downloader completed but no video file found.",
                context={"stdout": stdout[:2000], "stderr": stderr[:2000]},
            )

        video_path = video_files[0]
        meta = self._parse_metadata(out_dir, url, video_path)

        return RawDownload(
            metadata=meta,
            video_path=video_path,
            work_dir=out_dir,
            downloader=f"douyin@{self._detect_version()}",
        )

    def _parse_metadata(self, out_dir: Path, raw_url: str, video_path: Path) -> VideoMetadata:
        """Attempt to read metadata from JSON files produced by the CLI."""
        json_files = sorted(out_dir.rglob("*_data.json"))
        data: dict[str, Any] = {}
        if json_files:
            try:
                data = json.loads(json_files[0].read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                data = {}

        # Extract video id from JSON metadata (preferred) or URL
        video_id = data.get("aweme_id") or self._extract_video_id(raw_url) or "unknown"

        # Author is a dict with nickname/uid inside
        author_raw = data.get("author") or {}
        author = author_raw if isinstance(author_raw, str) else author_raw.get("nickname") or None
        author_id = (
            author_raw.get("unique_id") or author_raw.get("uid") or None
            if isinstance(author_raw, dict)
            else None
        )

        # Duration is reported in milliseconds
        duration_ms = data.get("duration") or data.get("video", {}).get("duration")
        duration_seconds = int(duration_ms / 1000) if duration_ms else None

        # Cover URL lives inside video.cover.url_list
        cover_raw = data.get("video", {}).get("cover") or {}
        cover_url = cover_raw.get("url_list", [None])[0] if isinstance(cover_raw, dict) else None

        # Tags embedded in desc as #hashtag
        desc = data.get("desc") or ""
        tags = re.findall(r"#([^\s#]+)", desc) if desc else []

        return VideoMetadata(
            platform="douyin",
            url=HttpUrl(raw_url),
            raw_url=raw_url,
            video_id=video_id,
            title=data.get("desc") or data.get("title") or None,
            author=author,
            author_id=author_id,
            published_at=self._parse_time(data.get("create_time")),
            duration_seconds=duration_seconds,
            description=desc or None,
            tags=tags,
            cover_url=cover_url,
            extra=data,
        )

    @staticmethod
    def _extract_video_id(url: str) -> str | None:
        m = re.search(r"video/(\d+)", url)
        if m:
            return m.group(1)
        m = re.search(r"/([^/]+)/?$", url)
        if m:
            return m.group(1)
        return None

    @staticmethod
    def _parse_time(value: Any) -> datetime | None:
        if isinstance(value, int):
            return datetime.fromtimestamp(value)
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                return None
        return None

    def _detect_version(self) -> str:
        try:
            return md.version("douyin-downloader")
        except Exception:
            return "unknown"
