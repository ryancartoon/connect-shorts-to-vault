"""Downloader registry with auto-discovery of built-in adapters.

Layer: infra  |  Exports: create_default_router.
"""

from __future__ import annotations

from connected_shorts.config import Config
from connected_shorts.domain.protocols import Downloader
from connected_shorts.infra.downloaders.douyin import DouyinDownloader
from connected_shorts.infra.downloaders.router import Router
from connected_shorts.infra.downloaders.tikhub import TikHubDownloader


def create_default_router(cfg: Config) -> Router:
    """Create a Router with all built-in downloaders.

    Priority (first-match):
        1. TikHub — multi-platform API covering CN platforms (Douyin, Bilibili,
           Xiaohongshu, Kuaishou, Weibo).
        2. Douyin — dedicated Douyin CLI fallback.
    """
    downloaders: list[Downloader] = [
        TikHubDownloader(cfg.downloaders.get("tikhub"), cfg.tikhub.api_key),
        DouyinDownloader(cfg.downloaders.get("douyin")),
    ]
    return Router(downloaders)
