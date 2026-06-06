# Protocols & Schemas — connected-shorts

> 所有类型签名都在 `src/connected_shorts/domain/` 下，外层只允许依赖这些类型。

## Metadata Schema（domain/schemas.py）

```python
from datetime import datetime
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl

Platform = Literal["douyin", "tiktok", "bilibili", "youtube_shorts", "xiaohongshu",
                    "wechat_channels", "kuaishou", "instagram", "twitter", "youtube",
                    "weibo", "unknown"]

class VideoMetadata(BaseModel):
    """下载器统一输出 —— 所有平台必须能填出这个模型。
    缺失字段一律 None，禁止用空串占位。"""
    platform: Platform
    url: HttpUrl                   # 规范化后的 URL（去掉跟踪参数）
    raw_url: str                   # 用户给的原始 URL（用于审计）
    video_id: str                  # 平台内 ID
    title: str | None = None
    author: str | None = None
    author_id: str | None = None
    published_at: datetime | None = None
    duration_seconds: int | None = None
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    cover_url: HttpUrl | None = None
    extra: dict = Field(default_factory=dict)

class RawDownload(BaseModel):
    """ingest 子命令产物。"""
    metadata: VideoMetadata
    video_path: Path
    work_dir: Path
    downloader: str                 # "tikhub@2.1.1"，可审计

class AudioFile(BaseModel):
    path: Path
    format: Literal["m4a", "mp3", "wav"]
    sample_rate_hz: int
    duration_seconds: float

class Transcript(BaseModel):
    text: str
    language: str | None = None
    segments: list[TranscriptSegment] = Field(default_factory=list)
    provider: str
    duration_seconds: float
    raw: dict = Field(default_factory=dict)

class KnowledgeNote(BaseModel):
    """write_note 子命令的输入 = host Agent 经过 ASR+LLM 后回填的结构化结果。"""
    source: VideoMetadata
    transcript: str
    summary: str
    key_points: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    auto_tags: list[str] = Field(default_factory=list)
    user_tags: list[str] = Field(default_factory=list)
    related_notes: list[str] = Field(default_factory=list)
    ingested_at: datetime
```

**契约**：`VideoMetadata` 是**所有下载器的唯一出口类型**。新增平台 = 写一个 `Downloader` 实现，让它输出这个模型。

## Protocols（domain/protocols.py）

```python
from pathlib import Path
from typing import Protocol, runtime_checkable
from .schemas import VideoMetadata, RawDownload, AudioFile, KnowledgeNote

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
    async def write(self, note: KnowledgeNote) -> Path: ...

@runtime_checkable
class Index(Protocol):
    def lookup_by_url(self, url: str) -> str | None: ...
    def upsert(self, url: str, note_path: str) -> None: ...
```

**为什么用 `Protocol` 而不是 `ABC`**：
- 测试时直接写 `class FakeDownloader: name="fake"; def can_handle(...): ...` 即可。
- 不强制继承，多个适配器可以独立演进。
- `runtime_checkable` 保留运行时 `isinstance` 能力用于路由。