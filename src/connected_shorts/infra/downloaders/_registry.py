"""Downloader registry with auto-discovery of built-in adapters.

Layer: infra  |  Exports: create_default_router.
"""

from __future__ import annotations

from connected_shorts.config import Config
from connected_shorts.domain.protocols import Downloader
from connected_shorts.infra.downloaders.douyin import DouyinDownloader
from connected_shorts.infra.downloaders.router import Router
from connected_shorts.infra.downloaders.tikhub import TikHubDownloader
from connected_shorts.infra.downloaders.ytdlp import YtDlpDownloader


def create_default_router(cfg: Config) -> Router:
    """Create a Router with all built-in downloaders.

    Priority (first-match):
        1. TikHub — multi-platform API (default for most URLs).
        2. Douyin — dedicated Douyin CLI fallback.
        3. yt-dlp — universal fallback for anything else.
    """
    downloaders: list[Downloader] = [
        TikHubDownloader(cfg.downloaders.get("tikhub")),
        DouyinDownloader(cfg.downloaders.get("douyin")),
        YtDlpDownloader(cfg.downloaders.get("ytdlp")),
    ]
    return Router(downloaders)
