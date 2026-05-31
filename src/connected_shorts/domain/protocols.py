"""Domain protocols (structural subtyping).

Layer: domain  |  Exports: Downloader, AudioExtractor, AsrProvider, KnowledgeWriter, Index.
All are @runtime_checkable so that router / tests can use isinstance.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from connected_shorts.domain.schemas import AudioFile, KnowledgeNote, RawDownload, Transcript


@runtime_checkable
class Downloader(Protocol):
    name: str

    def can_handle(self, url: str) -> bool: ...
    async def download(self, url: str, work_dir: Path) -> RawDownload: ...


@runtime_checkable
class AudioExtractor(Protocol):
    async def extract(self, video_path: Path, out_dir: Path) -> AudioFile: ...


@runtime_checkable
class AsrProvider(Protocol):
    name: str

    async def transcribe(
        self,
        audio: AudioFile,
        *,
        language: str | None = None,
        prompt: str | None = None,
    ) -> Transcript: ...


@runtime_checkable
class KnowledgeWriter(Protocol):
    async def write(self, note: KnowledgeNote) -> Path:
        """返回写入的 .md 路径. 实现负责: 模板渲染, 去重, 双链刷新, 原子写."""


@runtime_checkable
class Index(Protocol):
    def lookup_by_url(self, url: str) -> str | None: ...
    def upsert(self, url: str, note_path: str) -> None: ...
