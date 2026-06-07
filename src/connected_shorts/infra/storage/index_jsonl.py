"""Single-file JSONL index for URL deduplication.

Layer: infra  |  Exports: JsonlIndex.
Implements domain.protocols.Index.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any

from connected_shorts.config import Config
from connected_shorts.domain.ids import url_hash
from connected_shorts.domain.protocols import Index


class JsonlIndex(Index):
    """Append-only JSONL index with in-memory cache for reads."""

    def __init__(self, cfg: Config) -> None:
        self._root = cfg.output.dir
        self._rel_path = cfg.index.path
        self._index_path = self._root / self._rel_path
        self._cache: dict[str, str] = {}
        self._load()

    def lookup_by_url(self, url: str) -> str | None:
        return self._cache.get(url_hash(url))

    def upsert(
        self,
        url: str,
        note_path: str,
        *,
        platform: str | None = None,
        author: str | None = None,
        video_id: str | None = None,
        published_at: datetime | None = None,
    ) -> None:
        key = url_hash(url)
        self._cache[key] = note_path
        self._append(
            key=key,
            url=url,
            note_path=note_path,
            platform=platform,
            author=author,
            video_id=video_id,
            published_at=published_at,
        )

    def _load(self) -> None:
        if not self._index_path.exists():
            return
        for raw in self._index_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line:
                continue
            try:
                entry: dict[str, Any] = json.loads(line)
                self._cache[entry["url_hash"]] = entry["note_path"]
            except (json.JSONDecodeError, KeyError):
                continue

    def _append(
        self,
        *,
        key: str,
        url: str,
        note_path: str,
        platform: str | None,
        author: str | None,
        video_id: str | None,
        published_at: datetime | None,
    ) -> None:
        self._index_path.parent.mkdir(parents=True, exist_ok=True)
        entry: dict[str, Any] = {
            "url_hash": key,
            "url": url,
            "note_path": note_path,
            "platform": platform,
            "author": author,
            "video_id": video_id,
            "published_at": published_at.isoformat() if published_at else None,
            "indexed_at": _now_iso(),
        }
        with self._index_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()
