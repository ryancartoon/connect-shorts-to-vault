"""Core Pydantic schemas.

Layer: domain  |  Exports: VideoMetadata, RawDownload, AudioFile, Transcript, TranscriptSegment, KnowledgeNote, Platform.
Pure models; no I/O, no third-party calls beyond pydantic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl

Platform = Literal[
    "douyin",
    "tiktok",
    "bilibili",
    "youtube_shorts",
    "xiaohongshu",
    "kuaishou",
    "weibo",
    "wechat_channels",
    "unknown",
]


class VideoMetadata(BaseModel):
    """下载器统一输出 -- 所有平台必须能填出这个模型.

    缺失字段一律 None, 禁止用空串占位.
    """

    platform: Platform
    url: HttpUrl
    raw_url: str
    video_id: str
    title: str | None = None
    author: str | None = None
    author_id: str | None = None
    published_at: datetime | None = None
    duration_seconds: int | None = None
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    cover_url: HttpUrl | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class RawDownload(BaseModel):
    """ingest 子命令中间产物."""

    metadata: VideoMetadata
    video_path: Path
    work_dir: Path
    downloader: str


class AudioFile(BaseModel):
    path: Path
    format: Literal["mp3", "m4a", "wav"]
    sample_rate_hz: int
    duration_seconds: float


class TranscriptSegment(BaseModel):
    start_seconds: float
    end_seconds: float
    text: str


class Transcript(BaseModel):
    text: str
    language: str | None = None
    segments: list[TranscriptSegment] = Field(default_factory=list)
    provider: str
    duration_seconds: float
    raw: dict[str, Any] = Field(default_factory=dict)


class KnowledgeNote(BaseModel):
    """write_note 子命令的输入 = host Agent 经过 ASR+LLM 后回填的结构化结果."""

    source: VideoMetadata
    transcript: str
    summary: str
    key_points: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    auto_tags: list[str] = Field(default_factory=list)
    user_tags: list[str] = Field(default_factory=list)
    related_notes: list[str] = Field(default_factory=list)
    ingested_at: datetime
