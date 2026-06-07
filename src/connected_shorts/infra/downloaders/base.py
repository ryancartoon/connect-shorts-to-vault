"""Downloader base utilities: binary resolution and common subprocess helpers.

Layer: infra  |  Exports: resolve_bin, DownloaderBase.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from connected_shorts.config import DownloaderConfig
from connected_shorts.errors import DownloaderError


def resolve_bin(name: str, cfg: DownloaderConfig | None = None) -> Path:
    """Resolve a downloader binary using config -> vendor_dir -> PATH.

    Args:
        name: Binary name (e.g. "ffmpeg", "douyin-downloader").
        cfg: Optional DownloaderConfig from config.toml.

    Returns:
        Absolute path to the binary.

    Raises:
        DownloaderError if not found.
    """
    # 1. Explicit bin path
    if cfg and cfg.bin:
        p = Path(cfg.bin).expanduser()
        if p.exists():
            return p.absolute()
        # May be a name on PATH
        found = shutil.which(str(p))
        if found:
            return Path(found)

    # 2. Vendor directory
    if cfg and cfg.vendor_dir:
        vendor_bin = Path(cfg.vendor_dir).expanduser() / name
        if vendor_bin.exists():
            return vendor_bin.absolute()

    # 3. PATH fallback
    found = shutil.which(name)
    if found:
        return Path(found)

    raise DownloaderError(
        code="BIN_NOT_FOUND",
        message=f"Binary not found: {name}",
        context={
            "name": name,
            "config_bin": str(cfg.bin) if cfg and cfg.bin else None,
            "config_vendor_dir": str(cfg.vendor_dir) if cfg and cfg.vendor_dir else None,
        },
    )


class DownloaderBase:
    """Mixin providing common binary resolution for downloader implementations."""

    def __init__(self, name: str, cfg: DownloaderConfig | None = None) -> None:
        self._name = name
        self._cfg = cfg
        self._bin: Path | None = None

    @property
    def bin(self) -> Path:
        if self._bin is None:
            self._bin = resolve_bin(self._name, self._cfg)
        return self._bin

    def _build_cmd(self, *args: str) -> list[str]:
        return [str(self.bin), *args]

    def _log_context(self, **kwargs: Any) -> dict[str, Any]:
        return {"downloader": self._name, **kwargs}
