"""URL → Downloader routing.

Layer: infra  |  Exports: Router.
Picks the first registered downloader whose can_handle(url) returns True.
"""

from __future__ import annotations

from connected_shorts.domain.protocols import Downloader
from connected_shorts.errors import DownloaderError


class Router:
    """Simple first-match router for downloaders."""

    def __init__(self, downloaders: list[Downloader]) -> None:
        self._downloaders = list(downloaders)

    def match(self, url: str) -> Downloader:
        """Return the first downloader that can handle the URL."""
        for d in self._downloaders:
            if d.can_handle(url):
                return d
        raise DownloaderError(
            code="NO_DOWNLOADER",
            message=f"No downloader registered for URL: {url}",
            context={"url": url, "registered": [d.name for d in self._downloaders]},
        )

    def register(self, downloader: Downloader) -> None:
        """Append a downloader to the registry."""
        self._downloaders.append(downloader)
