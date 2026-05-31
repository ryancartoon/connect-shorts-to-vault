"""Downloader registry with auto-discovery of built-in adapters.

Layer: infra  |  Exports: create_default_router.
"""

from __future__ import annotations

from connected_shorts.config import Config
from connected_shorts.domain.protocols import Downloader
from connected_shorts.infra.downloaders.douyin import DouyinDownloader
from connected_shorts.infra.downloaders.router import Router
from connected_shorts.infra.downloaders.ytdlp import YtDlpDownloader


def create_default_router(cfg: Config) -> Router:
    """Create a Router with all built-in downloaders."""
    downloaders: list[Downloader] = [
        DouyinDownloader(cfg.downloaders.get("douyin")),
        YtDlpDownloader(cfg.downloaders.get("ytdlp")),
    ]
    return Router(downloaders)
