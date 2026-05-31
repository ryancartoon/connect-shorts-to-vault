# Agent.md — connected-shorts

> 本文件是 AI Agent 在本仓库进行长期协作开发时的**唯一权威指南**。
> 任何与本文档冲突的代码、注释、README 都以本文档为准。
> 修改了文档中明确约定的结构 / 接口 / 规范时，必须同步更新本文件。

---

## 0. 项目身份（必读）

| Key | Value |
|---|---|
| **项目名** | `connected-shorts` |
| **形态** | **OpenClaw Skill**（Anthropic Skills 标准：`SKILL.md` + 子命令脚本） |
| **定位** | **工具包 + 轻量 ASR 适配层**。LLM 编排由 OpenClaw 负责，但 ASR（语音→文本）由本项目通过**可插拔 Provider**直接调第三方 API。 |
| **职责边界** | 输入：一个短视频 URL。输出：一份写入本地 Obsidian Vault 的结构化 Markdown 笔记（含 frontmatter、双链、标签）。中间产物：transcript（由本项目产出）。 |
| **非职责** | ❌ 不做 LLM 调用（摘要/分类由 OpenClaw 完成）❌ 不做 RAG ❌ 不做 Embedding ❌ 不做向量库 ❌ 不做队列/Web 服务 |
| **触发方** | OpenClaw（用户通过 Telegram/微信 Bot 把链接转发给 OpenClaw，OpenClaw 调用本 Skill 的子命令） |
| **运行模型** | 同步、单次执行、纯函数式。一次调用 = 一条 URL = 一篇 Markdown。 |
| **语言** | Python 3.12+ |
| **包管理** | `uv` + `pyproject.toml`（**禁用** `requirements.txt`、`poetry`、`pipenv`） |

### 0.1 这个定位带来的关键架构后果

正因为本项目是 Skill 而非 Service，以下东西**当前阶段一律不要引入**（避免过度设计）：

- ❌ FastAPI / Flask / Web 框架
- ❌ Celery / RQ / Dramatiq / 任务队列
- ❌ Redis / PostgreSQL / 任何外部依赖服务
- ❌ LangChain / LlamaIndex / Haystack
- ❌ 任何 LLM SDK（`openai` 的 chat completions、`anthropic`、`litellm` 的 LLM 路由）
- ⚠️ ASR 客户端 **允许**引入（这是本项目职责），但必须通过 `AsrProvider` 协议封装，禁止散落调用
    - 已批准依赖：`httpx`（OpenAI 兼容族）、`dashscope`（阿里通义千问 ASR）
    - 新增 ASR provider 若需要新厂商 SDK → 必须在 PR 中评估能否走 OpenAI 兼容路径，无法兼容才允许引入新 SDK
- ❌ 任何向量数据库 / Embedding 模型
- ❌ 常驻进程 / Daemon / Watcher

引入上述任何一项前，**必须**在 PR 描述里说明：① 为什么 Skill 形态满足不了；② 是否能通过把能力下放给 OpenClaw 来解决。

---

## 1. 项目架构设计

### 1.1 分层架构（六边形 / Clean Architecture 简化版）

```
┌──────────────────────────────────────────────────────────────┐
│                  Skill Interface Layer                        │
│   SKILL.md  +  src/connected_shorts/cli/*.py  (OpenClaw 子命令入口)            │
│   职责：参数解析、JSON I/O、退出码、对外契约                  │
└──────────────────────────┬───────────────────────────────────┘
                           │ 调用
┌──────────────────────────▼───────────────────────────────────┐
│                  Application Layer (Use Cases)                │
│   src/connected_shorts/app/                                   │
│   职责：编排 use case（ingest_url、rebuild_index、...）       │
│   一个 use case = 一个 pure function: Input -> Output         │
└──────────────────────────┬───────────────────────────────────┘
                           │ 依赖抽象
┌──────────────────────────▼───────────────────────────────────┐
│                   Domain Layer (核心模型)                     │
│   src/connected_shorts/domain/                                │
│   - Schemas (pydantic)：VideoMetadata、KnowledgeNote、...    │
│   - Protocols：Downloader、AudioExtractor、KnowledgeWriter   │
│   - 纯逻辑：去重、双链解析、slug 生成、模板渲染              │
│   ⚠️ 此层零外部依赖（除 pydantic / stdlib）                  │
└──────────────────────────┬───────────────────────────────────┘
                           │ 实现
┌──────────────────────────▼───────────────────────────────────┐
│              Infrastructure Layer (适配器)                    │
│   src/connected_shorts/infra/                                 │
│   - downloaders/ : douyin (jiji262)、yt_dlp、...             │
│   - audio/       : ffmpeg 适配                                │
│   - storage/     : obsidian_vault、jsonl_index                │
│   - process/     : subprocess 封装、重试、超时                │
└──────────────────────────────────────────────────────────────┘
```

**依赖方向**：Interface → App → Domain ← Infra（**Domain 不依赖任何外层**）。

### 1.2 数据流（单次 ingest）

```
[OpenClaw]
   │ 1. 调用: uv run cshorts-ingest --url <URL>  (定义在 pyproject.toml [project.scripts])
   ▼
[ingest.py]                                  ── 解析参数、加载 config
   │ 2. ingest_url(url, vault, config) ──> 调 app 层
   ▼
[app/ingest_url.py]                          ── 编排 use case
   │
   ├─ 3. Downloader.resolve(url)  ──────────> 选择适配器（多平台路由）
   │      └─> infra/downloaders/douyin.py 调子进程 douyin-downloader
   │          产出: RawDownload { video_path, raw_meta, ... }
   │
   ├─ 4. AudioExtractor.extract(video_path)  ── ffmpeg 抽 .m4a
   │      产出: AudioFile
   │
   ├─ 5. ★ 返回中间产物给 OpenClaw（**不做 ASR / LLM**）★
   │      stdout 输出 JSON: { audio_path, raw_meta, work_dir }
   │
   │      ────── OpenClaw 在此调它自己的 ASR + LLM ──────
   │      OpenClaw 拿到 transcript + 结构化摘要后，再调下一条子命令：
   │
   ▼
[connected_shorts.cli.write_note]
   │ 6. write_note(payload, vault) ──> app 层
   ▼
[app/write_note.py]
   │
   ├─ 7. KnowledgeNote.build(...)             ── domain 纯函数：渲染、去重、双链
   ├─ 8. ObsidianVaultWriter.write(note)      ── infra：写文件、更新索引
   ├─ 9. Index.upsert(note)                   ── jsonl 索引（URL 哈希去重）
   ▼
[stdout JSON]  { note_path, was_update, links_created }
```

**关键设计点**：
- 本 Skill 由**两个独立子命令**组成：`ingest`（下载 + 抽音频）和 `write_note`（生成 Markdown）。
- 中间的 ASR、LLM、分类、摘要由 **OpenClaw 编排**，不属于本项目。
- 两个子命令之间通过 **JSON over stdout** 通信，互相不持有状态。

### 1.3 为什么这样切？

| 决策 | 原因 |
|---|---|
| 切成两条独立子命令而非一条端到端 | OpenClaw 是编排者，让它"插手"中间步骤就是它的本职。一条端到端命令会把 LLM 调用塞到本项目里，违反职责边界。 |
| Domain 零依赖 | 未来加任何平台、任何存储后端都不动 domain，长期演进的成本中心被锁死。 |
| 用 Protocol 而非 ABC | Python 3.12 的结构化子类型更轻，测试时随便 `class FakeDownloader: ...` 即可，无需继承。 |
| 子进程包装下载器 | `jiji262/douyin-downloader` 是独立 CLI 项目，硬集成会污染依赖树。子进程隔离 + 超时 + 重试是最稳的方案。 |

---

## 2. 项目目录结构

```
connected-shorts/
├── SKILL.md                       # ★ OpenClaw 入口（Anthropic Skills 标准）
├── Agent.md                       # ★ 本文件，AI 协作权威指南
├── README.md                      # 给人看的简介
├── pyproject.toml                 # uv 管理，PEP 621
├── uv.lock                        # 锁定文件（提交到 git）
├── .python-version                # 3.12
├── .env.example                   # 环境变量模板
├── .gitignore
├── ruff.toml                      # lint + format 配置
│
├── src/connected_shorts/
│   ├── __init__.py
│   ├── py.typed                   # PEP 561 marker
│   ├── config.py                  # pydantic-settings，统一读 env / config 文件
│   │
│   ├── cli/                       # ★ Skill 子命令入口（薄壳，仅做 I/O）
│   │   ├── __init__.py            # 注册为 [project.scripts] cshorts-* console scripts
│   │   ├── ingest.py              # → `cshorts-ingest`     下载 + 抽音频 + ASR → JSON
│   │   ├── write_note.py          # → `cshorts-write-note` 接 OpenClaw 结构化结果 → 写 Markdown
│   │   ├── reindex.py             # → `cshorts-reindex`    重建索引（Phase 2）
│   │   └── doctor.py              # → `cshorts-doctor`     自检：依赖 / ffmpeg / vault / API key
│   │
│   ├── domain/                    # ★ 核心模型与协议（零外部依赖）
│   │   ├── __init__.py
│   │   ├── schemas.py             # VideoMetadata, KnowledgeNote, AudioFile, ...
│   │   ├── protocols.py           # Downloader, AudioExtractor, KnowledgeWriter, Index
│   │   ├── ids.py                 # 稳定 ID / slug / URL 规范化
│   │   ├── templates.py           # Markdown 模板渲染（Jinja2）
│   │   └── links.py               # 双链解析、tag 规范化
│   │
│   ├── app/                       # ★ Use cases（编排，纯函数式）
│   │   ├── __init__.py
│   │   ├── ingest_url.py          # use case: URL → 下载 → 抽音频 → 中间产物
│   │   ├── write_note.py          # use case: 结构化结果 → Markdown
│   │   └── reindex.py
│   │
│   ├── infra/                     # ★ 适配器实现
│   │   ├── __init__.py
│   │   ├── downloaders/
│   │   │   ├── __init__.py
│   │   │   ├── base.py            # 公共子进程封装
│   │   │   ├── router.py          # URL → 适配器路由
│   │   │   ├── douyin.py          # 包装 jiji262/douyin-downloader
│   │   │   ├── ytdlp.py           # 通用兜底（B站/YouTube/Shorts/小红书部分支持）
│   │   │   └── _registry.py       # 注册表 + 自动发现
│   │   ├── audio/
│   │   │   └── ffmpeg.py          # 抽音频 / 转码 / 静音裁剪
│   │   ├── asr/                   # ★ 语音转文本 Provider
│   │   │   ├── __init__.py
│   │   │   ├── base.py            # AsrProvider 公共基类（重试、切片入口、脱敏日志）
│   │   │   ├── openai_compat.py   # OpenAI 兼容协议基类（openai / groq / siliconflow 共用）
│   │   │   ├── openai_whisper.py
│   │   │   ├── groq_whisper.py
│   │   │   ├── siliconflow_whisper.py
│   │   │   ├── dashscope_qwen.py  # ★ 阿里 Dashscope（qwen3-asr-flash），走官方 SDK
│   │   │   └── chunker.py         # 大音频切片（>25MB 自动切；dashscope 走 file:// 时 SDK 自管，可跳过）
│   │   ├── secrets/               # ★ 密钥来源适配
│   │   │   ├── __init__.py
│   │   │   ├── resolver.py        # env → cmd → keychain → file 顺序解析
│   │   │   └── keychain.py        # macOS Keychain 封装
│   │   ├── storage/
│   │   │   ├── obsidian.py        # Vault 写入器（双链、frontmatter、Tag）
│   │   │   └── index_jsonl.py     # 单文件 JSONL 索引（URL 哈希、note_path）
│   │   └── process/
│   │       ├── runner.py          # asyncio.subprocess + 超时 + 重试
│   │       └── retry.py           # 指数退避
│   │
│   └── logging_setup.py           # structlog 配置（含 *_key/*_token 脱敏）
│
├── templates/                     # ★ Markdown 模板（用户可改）
│   ├── note.md.j2                 # 默认知识笔记模板
│   └── note.minimal.md.j2
│
├── examples/                      # ★ 配置示例（进 Git，纯模板）
│   ├── config.example.toml        # 完整字段 + 注释
│   └── secrets.env.example        # secrets 模板（gitignore 真实文件）
│
├── tests/
│   ├── conftest.py
│   ├── domain/                    # 纯单测，禁外部依赖
│   ├── app/                       # use case 测试（用 Fake 替代 infra）
│   ├── infra/                     # 集成测试（标记 @pytest.mark.integration）
│   └── fixtures/                  # 样例 URL、样例 metadata json
│
└── docs/
    ├── adr/                       # Architecture Decision Records
    │   ├── 0001-skill-form.md
    │   ├── 0002-two-subcommand-split.md
    │   └── 0003-jsonl-index.md
    └── platforms.md               # 各平台 URL 识别规则 + 已知坑
```

### 2.1 命名约定

- 模块用 `snake_case`，类用 `PascalCase`，常量 `UPPER_SNAKE`。
- `protocols.py` 里的协议命名 = 角色名（`Downloader`、`KnowledgeWriter`），**不带 `I` 前缀**。
- 适配器命名 = 实现技术名（`DouyinDownloader`、`YtDlpDownloader`、`ObsidianVaultWriter`）。
- 一个文件一个核心导出，最多 300 行；超 300 行视作拆分信号。

---

## 3. 核心抽象设计

> 所有类型签名都在 `src/connected_shorts/domain/` 下，外层只允许依赖这些类型。

### 3.1 Metadata Schema（domain/schemas.py）

```python
from datetime import datetime
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl

Platform = Literal["douyin", "tiktok", "bilibili", "youtube_shorts", "xiaohongshu", "wechat_channels", "unknown"]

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
    tags: list[str] = Field(default_factory=list)   # 平台原生 tag
    cover_url: HttpUrl | None = None
    extra: dict = Field(default_factory=dict)       # 平台特有字段，原样保留

class RawDownload(BaseModel):
    """ingest 子命令产物。"""
    metadata: VideoMetadata
    video_path: Path
    work_dir: Path                  # 临时目录，调用方负责清理
    downloader: str                 # "douyin@v1.2.3"，可审计

class AudioFile(BaseModel):
    path: Path
    format: Literal["m4a", "mp3", "wav"]
    sample_rate_hz: int
    duration_seconds: float

class KnowledgeNote(BaseModel):
    """write_note 子命令的输入 = OpenClaw 经过 ASR+LLM 后回填的结构化结果。"""
    source: VideoMetadata           # 来自 ingest 阶段
    transcript: str                 # OpenClaw 的 ASR 结果
    summary: str                    # OpenClaw 的 LLM 摘要
    key_points: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)   # 知识主题（用于双链）
    auto_tags: list[str] = Field(default_factory=list)
    user_tags: list[str] = Field(default_factory=list)
    related_notes: list[str] = Field(default_factory=list)   # 笔记名（双链目标）
    ingested_at: datetime
```

**契约**：`VideoMetadata` 是**所有下载器的唯一出口类型**。新增平台 = 写一个 `Downloader` 实现，让它输出这个模型。

### 3.2 Protocols（domain/protocols.py）

```python
from pathlib import Path
from typing import Protocol, runtime_checkable
from .schemas import VideoMetadata, RawDownload, AudioFile, KnowledgeNote

@runtime_checkable
class Downloader(Protocol):
    name: str                       # "douyin", "ytdlp", ...

    def can_handle(self, url: str) -> bool: ...
    async def download(self, url: str, work_dir: Path) -> RawDownload: ...

@runtime_checkable
class AudioExtractor(Protocol):
    async def extract(self, video_path: Path, out_dir: Path) -> AudioFile: ...

@runtime_checkable
class KnowledgeWriter(Protocol):
    async def write(self, note: KnowledgeNote) -> Path:
        """返回写入的 .md 路径。实现负责：模板渲染、去重、双链刷新、原子写。"""

@runtime_checkable
class Index(Protocol):
    def lookup_by_url(self, url: str) -> str | None: ...   # → note_path or None
    def upsert(self, url: str, note_path: str) -> None: ...
```

**为什么用 `Protocol` 而不是 `ABC`**：
- 测试时直接写 `class FakeDownloader: name="fake"; def can_handle(...): ...` 即可。
- 不强制继承，多个适配器可以独立演进。
- `runtime_checkable` 保留运行时 `isinstance` 能力用于路由。

### 3.3 Pipeline（其实没有 pipeline）

由于"不需要队列、不需要任务系统"是明确决策，**不要**造 `Pipeline` / `Stage` / `Task` 类。
两个 use case 就是两个普通 async 函数：

```python
# app/ingest_url.py
async def ingest_url(url: str, *, config: Config) -> RawDownload: ...

# app/write_note.py
async def write_note(payload: NoteInput, *, config: Config) -> Path: ...
```

如果未来真的需要批处理，用 `asyncio.TaskGroup`（3.11+）足够，不要引入框架。

---

## 4. Workflow 设计

### 4.1 端到端（OpenClaw 视角）

```
用户 → Bot 发送 https://v.douyin.com/xxx
        │
        ▼
   OpenClaw 收到 URL，调度 connected-shorts skill
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ Step A — connected-shorts: ingest                          │
│   $ uv run cshorts-ingest --url <URL>                       │
│   内部依次：下载 → ffmpeg 抽音频 → ASR Provider 转写       │
│   产物（stdout JSON）：                                     │
│     { metadata, audio_path, transcript, work_dir }         │
└───────────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ Step B — OpenClaw 自己：LLM 提炼                           │
│   把 metadata + transcript 喂给 OpenClaw 的 LLM            │
│   得到结构化结果：summary / key_points / topics / tags     │
└───────────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ Step C — connected-shorts: write_note                      │
│   $ uv run cshorts-write-note --payload note.json           │
│   产物：                                                   │
│     - <vault>/Shorts/<slug>.md                             │
│     - <vault>/.connected-shorts/index.jsonl                │
│     - 双链刷新（topics → [[Topic]]）                       │
│   stdout JSON： { note_path, was_update }                  │
└───────────────────────────────────────────────────────────┘
        │
        ▼
   OpenClaw 把 note_path 回复给用户："已入库 ✅"
```

### 4.2 子命令契约（必须稳定，破坏性变更需 ADR）

**`cshorts-ingest`** (`src/connected_shorts/cli/ingest.py`)
- 入参：`--url <str>` `[--platform <str>]` `[--work-dir <path>]` `[--no-asr]`（仅下载，跳过 ASR，用于调试）
- 出参（stdout，单行 JSON）：
  ```json
  {
    "ok": true,
    "metadata": { ... VideoMetadata ... },
    "video_path": "/tmp/.../video.mp4",
    "audio_path": "/tmp/.../audio.m4a",
    "transcript": { "text": "...", "language": "zh", "provider": "openai-whisper-1", "segments": [...] },
    "work_dir": "/tmp/...",
    "downloader": "douyin@..."
  }
  ```
- 失败：退出码非 0 + stderr 写 `{"ok":false,"error":{"code":"...","message":"..."}}`。
- ASR 失败处理：若 `--no-asr` 或 ASR 失败重试用尽 → 仍返回 `ok:true`，但 `transcript=null`，并在 `warnings: ["asr_failed: ..."]` 中报告，由 OpenClaw 决定是否退化为"仅元数据笔记"。

**`scripts/write_note.py`**
- 入参：`--payload <path-to-json>` `[--vault <path>]` `[--template <name>]` `[--dry-run]`
- payload schema = `KnowledgeNote` 的 JSON 形式。
- 出参：
  ```json
  { "ok": true, "note_path": "...", "was_update": false, "links_created": ["[[Transformer]]"] }
  ```

### 4.3 失败模式与重试策略

| 阶段 | 失败类型 | 策略 |
|---|---|---|
| URL 路由 | 无适配器匹配 | 立即失败，错误码 `NO_DOWNLOADER` |
| 下载子进程 | 超时（默认 120s） | 重试 2 次，指数退避 2s/8s |
| 下载子进程 | 子进程非 0 退出 | 1 次重试，附带原始 stderr 上报 |
| ffmpeg | 编解码错误 | 不重试，立即失败（音轨问题再试也无用） |
| 写文件 | 目标已存在且哈希一致 | 视作幂等成功，`was_update=false` |
| 写文件 | 目标已存在但内容不同 | 默认覆盖 + 写 `.bak`；`--no-overwrite` 时失败 |

---

## 5. 技术选型

### 5.1 当前阶段选型表

| 类别 | 选择 | 版本 | 理由 | 何时换 |
|---|---|---|---|---|
| 包管理 | **uv** | 最新 | 用户要求；唯一现代选择，比 poetry/pdm 快一个数量级 | 不换 |
| Python | **3.12+** | 3.12 | TaskGroup、PEP 695 泛型、性能、`Self` 类型 | 3.13 稳定后升 |
| 数据建模 | **pydantic v2** | ≥2.7 | 跨边界类型安全、JSON 序列化、配置一站式 | 不换 |
| 配置 | **pydantic-settings** | ≥2.2 | 与 pydantic 同源，env / `.env` / 文件统一 | 不换 |
| 异步子进程 | **asyncio.subprocess**（stdlib） | — | 唯一的子进程调用场景，无需第三方 | 不换 |
| HTTP（如需） | **httpx** | 仅 infra/downloaders 用 | 同步异步双栈 | 不换 |
| 模板 | **Jinja2** | ≥3.1 | Markdown 模板渲染事实标准 | 不换 |
| 日志 | **structlog** | ≥24 | 结构化日志、JSON 输出适合被 OpenClaw 采集 | 不换 |
| CLI | **typer** | ≥0.12 | scripts/* 入口；自动 `--help`、类型驱动 | 不换 |
| 索引 | **JSONL 文件** | stdlib | 单用户 K 级数据足够，零依赖、Git 可读 | 数据破 10 万条换 sqlite |
| 视频下载（抖音） | **jiji262/douyin-downloader** | 子进程 | 用户指定 | 抖音改版严重时切 yt-dlp |
| 视频下载（通用兜底） | **yt-dlp** | 子进程 | B 站 / YouTube Shorts / 小红书部分支持 | 不换 |
| ASR HTTP 客户端 | **httpx**（已选） | ≥0.27 | OpenAI 兼容族走它（openai/groq/siliconflow），无需厂商 SDK | 不换 |
| ASR — Dashscope SDK | **dashscope** | ≥1.20 | Dashscope 走 `MultiModalConversation`，非 OpenAI 兼容；SDK 顺带处理本地文件→OSS 上传 | 不换 |
| Secrets 取数 | **stdlib `subprocess`** + macOS `security` | — | Keychain / 1Password CLI / pass 均走 `*_API_KEY_CMD` 接口；零额外依赖 | 不换 |
| TOML 解析 | **stdlib `tomllib`** | 3.11+ | Python 内置，无需 `tomli` | 不换 |
| 音频抽取 | **ffmpeg** | 子进程 | 事实标准 | 不换 |
| 测试 | **pytest + pytest-asyncio** | — | — | 不换 |
| Lint / Format | **ruff** | 最新 | 一个工具搞定 flake8+isort+black+pyupgrade | 不换 |
| 类型检查 | **mypy** strict | 最新 | domain 层强约束 | 评估 ty / pyright 后可换 |

### 5.2 现在不引入但**预留接口**的能力

| 能力 | 预留方式 | 触发条件 |
|---|---|---|
| 向量检索 | `domain/protocols.py` 留 `class Embedder(Protocol)` 与 `class VectorStore(Protocol)` 占位（注释掉），不写实现 | 笔记数 > 500 且 OpenClaw 自身 RAG 能力不够 |
| 知识图谱 | 双链已天然提供（topics → `[[Topic]]`），后续用 `obsidian-graph-export` 或自写小脚本扫 vault 即可 | 用户主动需要可视化时 |
| 多用户 | `Config.vault_path` 改成 `Config.profiles: dict[str, ProfileConfig]` | 出现第 2 个用户 |
| 任务队列 | 仅当 ingest 触发频率 > 10/min 且阻塞用户 | 目前完全用不到 |

### 5.3 显式拒绝的选型（以及原因）

| 拒绝 | 原因 |
|---|---|
| LangChain / LlamaIndex | 把简单的事情复杂化；本项目压根不调 LLM |
| Celery / RQ | 单用户、单链路、同步执行，引入队列 = 引入运维负担 |
| SQLAlchemy / Django ORM | JSONL 索引 + 文件系统就是数据库，且 Git 友好 |
| Poetry / PDM | uv 已胜出，不要混栈 |
| `requirements.txt` | 用户明令禁止 |
| 自实现 ASR / Whisper | 违反职责边界，OpenClaw 已提供 |

---

## 6. 开发规范

### 6.1 Typing

- **`from __future__ import annotations`** 全局打开。
- 公共 API（`domain/`、`app/`、`scripts/`）**必须**有完整 type hints。
- 用 PEP 695 语法：`def f[T](x: T) -> T: ...`。
- 严禁 `Any`，除非紧贴外部 JSON 边界，且加 `# noqa: ANN401` 加注释说明。
- `mypy --strict` 在 `src/connected_shorts/domain` 和 `src/connected_shorts/app` 必须通过；`infra/` 允许 `--no-strict-optional`。

### 6.2 Lint / Format

`ruff.toml`：

```toml
target-version = "py312"
line-length = 100

[lint]
select = ["E","F","W","I","N","UP","B","SIM","ASYNC","ANN","RUF","S","PL","TID","PT"]
ignore = ["ANN401", "PLR0913"]

[lint.per-file-ignores]
"tests/**" = ["S101", "ANN", "PLR2004"]
"scripts/**" = ["T201"]   # 允许 print（JSON 输出走 stdout）

[format]
quote-style = "double"
```

提交前必跑：`uv run ruff check . && uv run ruff format --check . && uv run mypy src`

### 6.3 测试

- **单测**：`tests/domain/`、`tests/app/`，禁用网络/文件系统（mock + fake）。
- **集成测试**：`tests/infra/`，加 `@pytest.mark.integration`，CI 默认跳过，本地 `uv run pytest -m integration` 跑。
- **契约测试**：每个 `Downloader` 实现必须跑 `tests/infra/_downloader_contract.py`（提供一个测试套件，新适配器导入即用）。
- 覆盖率目标：`domain/` 95%+，`app/` 85%+，`infra/` 不要求。

### 6.4 日志

```python
import structlog
log = structlog.get_logger(__name__)
log.info("download.start", url=url, platform=platform, attempt=1)
```

- 所有日志走 `structlog`，输出 JSON，写 stderr（stdout 留给 OpenClaw 的协议输出）。
- 事件名用 `dot.case`，键值用 `snake_case`。
- 禁止把整个 transcript / 大字段当日志值。

### 6.5 错误处理

- 自定义异常根：`connected_shorts.errors.ConnectedShortsError`。
- 分类：`DownloaderError`、`AudioError`、`StorageError`、`ConfigError`。
- 每个错误带 `code: str`（机器可读）、`message: str`、`context: dict`。
- 入口脚本 catch 根异常 → 转为 JSON 错误 → 非零退出码。

### 6.6 配置体系（CONFIG SYSTEM — 必读）

配置是这个项目最容易"长歪"的部分（路径散落、key 泄漏、本地能跑 OpenClaw 调不通）。本节是**强约定**。

#### 6.6.1 三类配置 + 三个来源

把配置切成三类，**绝不混用**：

| 类别 | 内容举例 | 推荐来源 | 是否进 Git |
|---|---|---|---|
| **A. Secrets**（密钥） | ASR API key、未来 LLM key、平台 cookie | macOS Keychain / 环境变量 | ❌ 绝不 |
| **B. User Preferences**（用户偏好） | Vault 路径、模板选择、ASR provider、超时、语言 | `config.toml` | ❌ 不进项目仓库 |
| **C. Defaults**（出厂默认） | 重试次数、子进程超时基线、模板查找顺序 | 代码里的 `Config` 默认值 | ✅ 进 |

#### 6.6.2 配置文件位置（按优先级，高 → 低覆盖）

```
1. CLI 显式参数         （--vault, --config 等，最高优先级）
2. 环境变量             CSHORTS_*
3. 项目级 .env          ./.env                          （开发调试用，gitignore）
4. 用户主配置 (TOML)    ~/.openclaw/skills/connected-shorts/config.toml   ★ 主战场
5. XDG fallback         ~/.config/connected-shorts/config.toml   （非 OpenClaw 环境用）
6. 代码内默认值
```

**主战场**是 `~/.openclaw/skills/connected-shorts/config.toml`（按你的选择）。约定：

- 该路径**可被环境变量覆盖**：`CSHORTS_CONFIG_PATH=/some/where/config.toml`
- 该文件**永远是 TOML**（不是 YAML、不是 JSON）—— 注释友好、人类可读、stdlib 内置 `tomllib`
- Secrets **绝不**写入此文件；该文件可以是 0644 权限，可以被备份

#### 6.6.3 Secrets：API Key 的存放（强制规范）

按以下顺序解析 ASR API key（其它密钥同理）：

```
1. 环境变量  CSHORTS_ASR_API_KEY           （OpenClaw 拉起子进程时注入，首选）
2. 环境变量  CSHORTS_ASR_API_KEY_CMD       （指向一条 shell 命令，stdout 即 key，用于接 keychain/pass/op）
3. macOS Keychain  service="connected-shorts", account="asr.<provider>"
4. 文件      ~/.openclaw/skills/connected-shorts/secrets.env   （chmod 600，gitignore）
5. ❌ 没有就报错；绝不静默
```

**严禁**：
- ❌ 在 `config.toml` 中写明文 key
- ❌ 在代码里写默认 key
- ❌ 把 key 打进任何日志（`structlog` 处理器统一脱敏 `*_key`/`*_token` 字段）
- ❌ 把 key 写进 `RawDownload.downloader` 或任何 stdout JSON

**推荐**：用 macOS Keychain，一次设置永久生效，且 Git 永远碰不到。

```bash
# 一次性写入
security add-generic-password \
  -s "connected-shorts" \
  -a "asr.openai" \
  -w "sk-xxxxxxxx"

# 程序内取（由 infra/secrets/keychain.py 封装）
security find-generic-password -s "connected-shorts" -a "asr.openai" -w
```

`CSHORTS_ASR_API_KEY_CMD` 的用法举例（更通用，兼容 1Password CLI、`pass` 等）：

```bash
export CSHORTS_ASR_API_KEY_CMD='op read "op://Personal/OpenAI/api_key"'
```

#### 6.6.4 第三方下载器路径（jiji262 / yt-dlp / ffmpeg）

支持**两种安装方式**（按你选择）：

**模式 A：用户自装（推荐）**
- 在 `config.toml` 写绝对路径，或在 PATH 中能找到。
- `doctor.py` 启动时探测：`which douyin-downloader` / `which yt-dlp` / `which ffmpeg`。

**模式 B：Skill 引导安装**
- `doctor.py --install` 子命令：
  - `ffmpeg` → 提示用 `brew install ffmpeg`（不替用户跑，避免污染系统）
  - `yt-dlp` → `uv tool install yt-dlp`（uv 的 tool 沙箱，不污染本项目依赖）
  - `jiji262/douyin-downloader` → `git clone` 到 `~/.openclaw/skills/connected-shorts/vendor/douyin-downloader`，并 `uv venv` 装其依赖
- 安装成功后**自动写回** `config.toml`，免得用户手填路径

**路径解析逻辑**（`infra/downloaders/base.py` 实现）：

```
1. config.downloaders.<name>.bin  显式路径    → 直接用
2. config.downloaders.<name>.vendor_dir       → 用 vendored 安装
3. shutil.which("<name>")                     → PATH 兜底
4. 找不到 → DownloaderError(code="BIN_NOT_FOUND")，给出三种修复指引
```

#### 6.6.5 ASR Provider 抽象（核心）

ASR 由本项目调用，**必须**走 Provider 协议，禁止散落：

```python
# src/connected_shorts/domain/protocols.py
class AsrProvider(Protocol):
    name: str
    async def transcribe(
        self,
        audio: AudioFile,
        *,
        language: str | None = None,
        prompt: str | None = None,
    ) -> Transcript: ...

# src/connected_shorts/domain/schemas.py
class Transcript(BaseModel):
    text: str
    language: str | None = None
    segments: list[TranscriptSegment] = Field(default_factory=list)
    provider: str               # "openai-whisper-1" / "groq-whisper-large-v3" / ...
    duration_seconds: float
    raw: dict = Field(default_factory=dict)   # provider 原样响应，审计用
```

内置 Provider 实现（`src/connected_shorts/infra/asr/`）：

| Provider | 用什么 | 调用形态 | 何时选 |
|---|---|---|---|
| `openai_whisper` | OpenAI `audio/transcriptions` (whisper-1 / gpt-4o-transcribe) | httpx 直连 | OpenAI 账号，质量稳 |
| `groq_whisper` | Groq `whisper-large-v3` | httpx 直连 | 想要 10× 速度，价格更低 |
| `siliconflow_whisper` | 硅基流动等国内 OpenAI 兼容端点 | httpx 直连 | 国内网络优先 |
| `dashscope_qwen` | 阿里 Dashscope `MultiModalConversation.call` (qwen3-asr-flash) | **官方 SDK**（非 OpenAI 兼容） | **国内默认推荐**；中文识别效果好；本地文件 SDK 自动上传到 OSS |
| `local_whisper`（预留） | `faster-whisper` 本地推理 | 本地 | 离线 / 隐私敏感；Phase 2 再实现 |

**架构分组**：
- **OpenAI 兼容组**（前三个）共享 `infra/asr/openai_compat.py` 基类，新增同类 provider = 改 `base_url` + `model`，1 文件 30 行。
- **Dashscope 独立实现**：API 形态完全不同（messages-based + asr_options + OSS 上传），独立成 `infra/asr/dashscope_qwen.py`，依赖 `dashscope` SDK。**不要**强行套进 OpenAI 兼容基类。

**Dashscope 实现要点**（写代码时务必遵守）：
```python
# infra/asr/dashscope_qwen.py
import dashscope
from dashscope.aigc.multimodal_conversation import AioMultiModalConversation

class DashscopeQwenAsr:
    name = "dashscope_qwen"

    def __init__(self, cfg: AsrConfig):
        self._cfg = cfg
        self._api_key = cfg.api_key.get_secret_value()
        if cfg.base_url:                                  # 国际站 / 私有部署可改
            dashscope.base_http_api_url = cfg.base_url

    async def transcribe(self, audio: AudioFile, *, language=None, prompt=None) -> Transcript:
        # 1. 本地文件用 file:// 让 SDK 自动上传到 OSS（≤ 100 MB；大于则提前切片）
        audio_ref = f"file://{audio.path.resolve()}"
        messages = [
            {"role": "user", "content": [{"audio": audio_ref}]},
        ]
        if prompt:                                         # 系统提示（领域词、说话人背景等）
            messages.append({"role": "system", "content": [{"text": prompt}]})

        # 2. 关键参数：result_format / asr_options
        resp = await AioMultiModalConversation.call(
            model=self._cfg.model,                          # 默认 "qwen3-asr-flash"
            messages=messages,
            api_key=self._api_key,
            result_format="message",
            asr_options={
                "language": language or self._cfg.language or "auto",
                "enable_lid": True,                         # 语种识别
                # "enable_itn": True,                       # 逆文本规范化（数字、日期）
            },
        )

        # 3. 响应解析：resp.output.choices[0].message.content 是 list[dict]
        if resp.status_code != 200:
            raise AsrError(code="DASHSCOPE_HTTP", message=resp.message, context={"request_id": resp.request_id})
        parts = resp.output.choices[0].message.content
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        annotations = resp.output.choices[0].message.get("annotations", [])

        return Transcript(
            text=text,
            language=_lang_from_annotations(annotations),
            provider=f"dashscope:{self._cfg.model}",
            duration_seconds=audio.duration_seconds,
            raw={"request_id": resp.request_id, "annotations": annotations},
        )
```

**dashscope SDK 的几个陷阱（已踩，必须知道）**：
1. **它不是 OpenAI 兼容**：用 `dashscope.MultiModalConversation`，不是 `openai.audio.transcriptions`。
2. **本地音频两种路径**：`file://<abs_path>` 触发 SDK 自动上传 OSS；http URL 直接用。**不要**自己实现 OSS 上传。
3. **国际版要切端点**：海外用户用 `dashscope.base_http_api_url = "https://dashscope-intl.aliyuncs.com/api/v1/"`。
4. **`asr_options.language`** 取 `"zh"` / `"en"` / `"ja"` / `"auto"`；与配置层 `AsrConfig.language` 直接映射。
5. **响应解析**：`message.content` 是 list of dict，**不是字符串**，要 join `text` 字段；语种在 `message.annotations`。
6. **大文件**：dashscope 单次音频上限约 100 MB / 3 分钟（按模型不同），仍建议跑 `chunker.py` 在 client 端切片，避免长文件失败。
7. **没有原生 async**：用 `dashscope.aigc.AioMultiModalConversation`（注意是 `Aio` 前缀），别用 `MultiModalConversation` 在 `asyncio.to_thread` 里包装——会阻塞调度。

#### 6.6.6 配置 Schema（pydantic-settings 完整范例）

```python
# src/connected_shorts/config.py
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict, TomlConfigSettingsSource

class DownloaderConfig(BaseModel):
    bin: Path | None = None
    vendor_dir: Path | None = None
    timeout_seconds: int = 120
    extra_args: list[str] = Field(default_factory=list)

class AsrConfig(BaseModel):
    provider: Literal[
        "openai_whisper",
        "groq_whisper",
        "siliconflow_whisper",
        "dashscope_qwen",          # ★ 阿里通义千问 ASR（国内推荐默认）
        "local_whisper",
    ] = "dashscope_qwen"
    model: str = "qwen3-asr-flash"
    base_url: str | None = None                 # OpenAI 兼容端点；dashscope 改 base_http_api_url
    language: str | None = None                 # None/"auto" = 自动检测
    timeout_seconds: int = 300
    max_audio_mb: int = 25                      # OpenAI 兼容族超过自动切片；dashscope 走 file:// 时由 SDK 处理
    api_key: SecretStr | None = None            # 不在 config.toml 出现；只接受 env / keychain / cmd
    extra_options: dict = Field(default_factory=dict)   # provider 特有参数（如 dashscope asr_options 覆盖）

class VaultConfig(BaseModel):
    path: Path
    notes_subdir: str = "Shorts"
    topics_subdir: str = "Topics"
    template: str = "note.md.j2"
    overwrite_policy: Literal["overwrite", "backup", "skip", "fail"] = "backup"

class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CSHORTS_",
        env_nested_delimiter="__",              # CSHORTS_ASR__PROVIDER=groq_whisper
        env_file=".env",
        toml_file=None,                          # 运行时填，见下
        extra="ignore",
    )

    vault: VaultConfig
    asr: AsrConfig = AsrConfig()
    downloaders: dict[str, DownloaderConfig] = Field(default_factory=dict)
    work_dir: Path = Path("/tmp/connected-shorts")
    log_level: Literal["DEBUG","INFO","WARNING","ERROR"] = "INFO"

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings):
        # 加入 TOML 源（pydantic-settings >=2.2）
        toml_path = _resolve_toml_path()         # 见 6.6.2 优先级链
        return (init_settings, env_settings, dotenv_settings, TomlConfigSettingsSource(settings_cls, toml_file=toml_path), file_secret_settings)
```

`api_key` 是 `SecretStr`，序列化时自动变 `**********`，杜绝日志泄漏。

#### 6.6.7 完整配置示例

**主配置文件：`~/.openclaw/skills/connected-shorts/config.toml`**

```toml
# connected-shorts main config — secrets are NOT stored here

work_dir = "/tmp/connected-shorts"
log_level = "INFO"

[vault]
path = "/Users/ryan/Documents/ObsidianVault"
notes_subdir = "Shorts"
topics_subdir = "Topics"
template = "note.md.j2"
overwrite_policy = "backup"

[asr]
provider = "dashscope_qwen"
model = "qwen3-asr-flash"
# base_url = "https://dashscope-intl.aliyuncs.com/api/v1/"   # 国际版才需要
language = "zh"
timeout_seconds = 300
max_audio_mb = 25
# extra_options.asr_options.enable_itn = true    # provider 特有参数

# ─── 下载器 ───
# bin 显式指定 → 用它；否则 fall back 到 PATH；都没有再用 vendor_dir
[downloaders.douyin]
# 模式 A：用户自装并指定
bin = "/Users/ryan/.local/bin/douyin-downloader"
# 模式 B：Skill 引导安装到 vendor 目录（doctor.py --install 自动写入）
# vendor_dir = "/Users/ryan/.openclaw/skills/connected-shorts/vendor/douyin-downloader"
timeout_seconds = 120
extra_args = ["--no-watermark"]

[downloaders.ytdlp]
bin = "yt-dlp"          # 走 PATH
timeout_seconds = 180

[downloaders.ffmpeg]
bin = "ffmpeg"
```

**Secrets：环境变量（推荐 OpenClaw 注入）**

```bash
# 在 OpenClaw 拉起本 Skill 子进程时由 OpenClaw 注入
export CSHORTS_ASR__API_KEY="sk-xxxxxxxx"

# 或者：让 Skill 自己从 1Password / pass / keychain 取
export CSHORTS_ASR_API_KEY_CMD='security find-generic-password -s connected-shorts -a asr.openai -w'
```

**项目级开发用 `.env`（gitignore）**

```bash
# 仅本地开发；CI / 生产由 env / keychain 提供
CSHORTS_VAULT__PATH=/Users/ryan/Documents/ObsidianVault-Test
CSHORTS_ASR__API_KEY=sk-test-xxxxxxxx
CSHORTS_LOG_LEVEL=DEBUG
```

#### 6.6.8 `doctor.py` 的职责（配置自检）

```
$ uv run python scripts/doctor.py

Connected-Shorts Doctor
─────────────────────────────────────────────────
✓ Python 3.12.4
✓ Config loaded     ~/.openclaw/skills/connected-shorts/config.toml
✓ Vault writable    /Users/ryan/Documents/ObsidianVault
✓ Work dir          /tmp/connected-shorts
✓ ffmpeg            /opt/homebrew/bin/ffmpeg (6.1.1)
✓ yt-dlp            /Users/ryan/.local/bin/yt-dlp (2024.05.27)
✗ douyin-downloader NOT FOUND
    Try:  uv run python scripts/doctor.py --install douyin
          or set [downloaders.douyin] bin = "..." in config.toml
✓ ASR provider      dashscope_qwen (model=qwen3-asr-flash)
✓ ASR api key       loaded from env CSHORTS_ASR__API_KEY (sk-***...xxxx)
✓ Dashscope SDK     1.20.11  endpoint=https://dashscope.aliyuncs.com/api/v1/
✓ Templates         note.md.j2, note.minimal.md.j2
─────────────────────────────────────────────────
1 issue. Run with --install to attempt auto-fix.
```

**`doctor.py` 必须有的子能力**：
- `--install <name>`：触发模式 B 的引导安装
- `--print-config`：打印**脱敏后**的最终生效配置（用于 OpenClaw 调试）
- `--write-default`：在 `~/.openclaw/skills/connected-shorts/config.toml` 写出带注释的默认模板（首次安装跑一次）

#### 6.6.9 测试时如何注入配置

测试**绝不**读真实 `~/.openclaw/`。统一用 fixture：

```python
# tests/conftest.py
@pytest.fixture
def config(tmp_path) -> Config:
    return Config(
        vault=VaultConfig(path=tmp_path / "vault"),
        asr=AsrConfig(provider="dashscope_qwen", model="qwen3-asr-flash", api_key=SecretStr("sk-test")),
        downloaders={"douyin": DownloaderConfig(bin=Path("/bin/echo"))},  # 用 echo 假装下载器
        work_dir=tmp_path / "work",
    )
```

集成测试用真实 key 时，从 env 取并 `pytest.skip` 若缺失：

```python
@pytest.fixture
def real_asr_key() -> str:
    key = os.environ.get("CSHORTS_ASR__API_KEY")
    if not key:
        pytest.skip("CSHORTS_ASR__API_KEY not set; skipping integration test")
    return key
```

#### 6.6.10 配置变更规范（强约束）

- 新增任意配置字段 → 同步更新：
  1. `src/connected_shorts/config.py` 的 pydantic 模型
  2. `~/.openclaw/skills/connected-shorts/config.example.toml`（仓库 `examples/` 下保留一份示例）
  3. `Agent.md` 本节
  4. `SKILL.md`（仅当影响 OpenClaw 调用方式时）
- 配置字段**重命名**或**删除** → 必须 ADR + 在 `Config` 里保留**至少一个版本**的 alias + 弃用日志
- 任何字段类型变更 → 视为破坏性，必须 ADR

### 6.7 Git

- 分支：`main`（保护）+ feature 分支。
- Commit：Conventional Commits（`feat:`/`fix:`/`refactor:`/`docs:`/`test:`/`chore:`）。
- 每个 PR ≤ 400 行 diff（超出请拆）。
- 任何破坏 `scripts/*.py` 输入输出契约的改动 → 必须新增 ADR。

---

## 7. Agent 协作规范（AI Friendly）

> 本节专门写给所有未来要在这个仓库里改代码的 AI Agent（包括 OpenClaw 自己、Claude Code、OpenCode、Cursor、Codex 等）。

### 7.1 模块边界（**最重要的一条**）

| 你要做的事 | 你只能改 | 你绝不能动 |
|---|---|---|
| 加一个新平台下载器 | `infra/downloaders/<new>.py` + `_registry.py` | `domain/`、`app/`、其他平台 |
| 改 Markdown 模板 | `templates/*.j2` | `domain/templates.py` 的渲染逻辑（除非加新变量） |
| 修复 ffmpeg 抽音频 bug | `infra/audio/ffmpeg.py` | `domain/schemas.py:AudioFile`（如要改字段先发 ADR） |
| 改 Skill 子命令的参数 | `scripts/*.py` + `SKILL.md` + ADR | `app/` use case 的签名 |
| 引入新依赖 | `pyproject.toml` + Agent.md §5.1 + PR 说明 | — |

**违反边界 = PR 被拒**，无论代码多漂亮。

### 7.2 文档规范

每个**公共**函数/类必须有 docstring，格式：

```python
def slugify(title: str, *, max_length: int = 60) -> str:
    """把视频标题转为文件名安全的 slug。

    Args:
        title: 原始标题，可包含中文、emoji、空格。
        max_length: 截断长度，按字符算（非字节）。

    Returns:
        小写、连字符分隔、纯 ASCII+中文的 slug。

    Examples:
        >>> slugify("Transformer 原理 #1")
        'transformer-原理-1'
    """
```

每个模块顶部必须有一行注释说明**这个模块属于哪一层、对外暴露什么**：

```python
# Layer: domain  | Exports: VideoMetadata, KnowledgeNote, AudioFile
# Pure logic; no I/O, no third-party calls beyond pydantic.
```

### 7.3 Prompt 规范（与 OpenClaw 通信）

虽然本项目自己**不**调 LLM，但 `SKILL.md` 是给 OpenClaw 看的 prompt。SKILL.md 必须：

1. **第一段 30 字内**说清能力（OpenClaw 用它做工具选择）。
2. **明确列出**每个子命令的 input/output JSON schema（OpenClaw 据此构造调用参数）。
3. **明确写出**典型工作流，告诉 OpenClaw "先调 A，拿结果做 ASR+LLM，再调 B"。
4. 避免内部实现细节（OpenClaw 不需要知道用了 ffmpeg）。

### 7.4 Task 拆分准则（给 Agent 派活时）

把一个需求按以下顺序问自己：
1. 这个改动是否跨越多层？ → **拆**。一个 PR 只动一层。
2. 是否新增/修改对外契约？ → **先写 ADR + 改 SKILL.md，再写代码**。
3. 是否能从 `domain/` 单测驱动？ → **能就先写测试**。
4. infra 改动 → 必须有契约测试。

### 7.5 Code Generation 策略

派给 AI 的提示，必须显式包含：
- 本文件路径（`Agent.md`）的链接。
- 涉及到的层（domain / app / infra / scripts）。
- 涉及到的协议（如 `Downloader`）。
- 是否需要更新 `SKILL.md` 与 `templates/`。

**坏例子**：「帮我加 B 站下载支持」
**好例子**：「在 `infra/downloaders/bilibili.py` 新建 `BilibiliDownloader`，实现 `domain.protocols.Downloader`，URL 形如 `bilibili.com/video/BV...` 与 `b23.tv/...`；包装 yt-dlp 子进程；在 `_registry.py` 注册；运行 `tests/infra/_downloader_contract.py` 验证；不要改 domain。」

### 7.6 ADR（Architecture Decision Record）

任何**架构级**决策必须在 `docs/adr/` 留档：

```
docs/adr/NNNN-<kebab-title>.md

## Status
Accepted | Superseded by ADR-XXXX

## Context
<为什么需要决策>

## Decision
<选了什么>

## Consequences
<利弊、迁移成本>

## Alternatives Considered
<候选方案 + 拒绝原因>
```

触发 ADR 的事件：
- 改任何 `scripts/*.py` 的 stdout JSON 字段
- 改 `domain/schemas.py` 任何字段
- 引入任何 §5.1 表里没有的依赖
- 替换某个核心适配器

---

## 8. 演进路线图

> 关键原则：**每个 Phase 都不应破坏前一个 Phase 的契约**。Phase 5 仍然能调 Phase 1 的 `ingest.py`。

### Phase 1 — MVP 闭环（首版即交付，1~2 周）

**目标**：抖音链接 → Obsidian 中出现一篇结构化笔记。

- [x] 项目骨架（uv / pyproject / ruff / mypy / pytest）
- [x] `domain/` 完整：schemas、protocols、templates、ids、links
- [x] `infra/downloaders/douyin.py`（包装 jiji262 项目）
- [x] `infra/downloaders/ytdlp.py`（通用兜底；覆盖 B 站 / YouTube Shorts）
- [x] `infra/downloaders/router.py`（URL → 适配器）
- [x] `infra/audio/ffmpeg.py`
- [x] `infra/storage/obsidian.py`（frontmatter + 双链 + 原子写）
- [x] `infra/storage/index_jsonl.py`（URL 哈希去重）
- [x] `scripts/ingest.py` + `scripts/write_note.py` + `scripts/doctor.py`
- [x] `SKILL.md` 通过 OpenClaw 实际调用走通一次
- [x] 6 个平台至少 2 个可用（抖音 + B 站）

### Phase 2 — 平台广度 + 体验打磨（1 个月）

- 补全 TikTok / 小红书 / 视频号（小红书与视频号注意反爬，必要时记 ADR 标"best effort"）。
- 增量更新：同 URL 二次入库时检测内容变化，写入差异附录。
- 双链智能化：从 `topics` 推断的 `[[…]]` 自动创建 stub 笔记到 `vault/Topics/`。
- 模板系统：暴露 `templates/` 给用户自定义；提供 `note.minimal.md.j2`、`note.academic.md.j2`。
- `scripts/reindex.py`：扫描 vault，重建 jsonl 索引，修复孤儿链接。

### Phase 3 — 检索接口（按需）

> 仅当用户在 OpenClaw 里说"找我之前看的关于 X 的视频"，且 OpenClaw 自身搜索不够时启动。

- 新增 `scripts/search.py`：BM25（`rank-bm25` 单文件库，零服务）。
- 输出 JSON 列表给 OpenClaw，OpenClaw 自己做 rerank / 答题。
- **本项目不实现 LLM 调用**，仍由 OpenClaw 把搜出的笔记内容喂给它自己。

### Phase 4 — 向量化 / RAG（如果 Phase 3 不够）

- 加 `domain/protocols.py:Embedder` 协议。
- 实现两个适配器：`infra/embed/openclaw.py`（让 OpenClaw 提供 embedding 服务）+ `infra/embed/local.py`（`sentence-transformers` 本地兜底）。
- 向量库选 **chromadb**（embed 文件即数据库，零运维），不要上 Qdrant/Weaviate。
- 新增 `scripts/build_vectors.py` + `scripts/search_vectors.py`。
- ⚠️ **风险点**：embedding 模型升级会让旧向量失效。设计时把模型名写入向量条目元数据，重建时按需。

### Phase 5 — Personal AI Learning System（远期）

- 知识图谱可视化：扫双链生成 GraphML / d3 网页（参考 `graphify` skill 的模式）。
- 学习分析：基于笔记的时间序列分析（按主题 / 平台 / 作者的入库频率）。
- 主动复习：根据遗忘曲线给 OpenClaw 输出"该复习的笔记"。
- 多模态：保留截帧 / OCR / 字幕原始时间轴（仍交给 OpenClaw 做 LLM 理解）。

### 演进时**绝不**做的事

- ❌ 不要把 OpenClaw 的 LLM/ASR 能力"内化"到本项目（违反职责边界）。
- ❌ 不要为了"通用性"把本项目改成 Web 服务（破坏 Skill 形态）。
- ❌ 不要在 domain 层加任何 I/O。
- ❌ 不要因为某个适配器失效而下线核心 use case（应通过路由 fallback 解决）。

---

## 9. 已识别的风险与替代方案

| 风险 | 影响 | 缓解 / 替代 |
|---|---|---|
| `jiji262/douyin-downloader` 不再维护 / 抖音改版 | 抖音入库失败 | 设计上下载器已可插拔；fallback 到 yt-dlp；监控 `doctor.py` 报警 |
| ASR API key 泄漏（日志 / stdout JSON） | 资金损失 + 隐私 | `SecretStr` + `structlog` 脱敏处理器 + stdout JSON schema 单测断言不含 `*key*`/`*token*`/`sk-*` |
| ASR 服务限流 / 中断 | 入库失败 | 重试 2 次 + 指数退避；失败不阻塞流程，`transcript=null` 退化为仅元数据笔记；OpenClaw 决定是否再次触发 |
| ASR 长音频超额（>25MB / 长视频） | 单条请求失败 | `infra/asr/chunker.py` 按静音段切片 + 并发上传 + 文本顺序拼回 |
| 用户切换 ASR Provider | 旧笔记仍能复读 | `Transcript.provider` 字段持久化到 frontmatter，审计可查 |
| Dashscope OSS 上传依赖网络 | 本地大文件转写慢 | `file://` 上传 ≤ 100 MB；超过则强制 `chunker.py` 切片；离线场景切 `local_whisper` |
| Dashscope SDK 升级破坏 message 结构 | 解析失败 | 锁定 `dashscope>=1.20,<2.0`；契约测试用 `tests/fixtures/dashscope_response_*.json` 回放 |
| 短视频平台风控（小红书、视频号尤甚） | 间歇性下载失败 | 不在 Phase 1 范围；Phase 2 用 cookie 注入 + 限速；标注"best effort"层级 |
| Obsidian Vault 被用户同时手改 | 写冲突 / `.bak` 堆积 | 原子写（写临时文件 + `os.replace`）；冲突时 `.bak.<timestamp>` 而非覆盖；`scripts/doctor.py` 提供清理 |
| JSONL 索引随时间膨胀 | 加载慢 | Phase 1 量级（< 10k 条）无影响；超过则切 sqlite（schema 已设计为字段单纯，迁移 1 小时内可完成） |
| 子进程下载产物结构跨版本变化 | 解析失败 | 适配器内做 schema 探测 + 版本号记录在 `RawDownload.downloader`；契约测试守护 |
| OpenClaw 调用契约变化 | Skill 被废 | SKILL.md 锁版本号；契约变更走 ADR；保留旧子命令至少 1 个大版本 |
| `Protocol` + `runtime_checkable` 性能 | 高频调用慢 | 路由只在入口一次性匹配，非热路径，无影响 |
| 用户多设备（Mac + iPad） | Vault 同步冲突 | 推荐用户启用 Obsidian Sync 或 iCloud；本项目不解决多端写问题（明确范围外） |

---

## 10. 快速上手（给新加入的 AI Agent 看）

```bash
# 1. 装依赖
uv sync --all-extras

# 2. 自检
uv run python scripts/doctor.py

# 3. 跑一遍最小 ingest（不会真的下载，使用 fixture）
uv run pytest tests/app -q

# 4. 真实下载一条（需要 ffmpeg 与 douyin-downloader 在 PATH）
uv run python scripts/ingest.py --url "https://v.douyin.com/xxxxxx/"

# 5. 模拟 OpenClaw 回填后写笔记
uv run python scripts/write_note.py --payload tests/fixtures/sample_payload.json
```

**在你写任何代码之前，先回答自己 3 个问题**：

1. 我要改的东西属于哪一层？（domain / app / infra / scripts / templates）
2. 我是否需要修改任何 §3 的 schema 或 §4.2 的契约？（如果是 → 先写 ADR）
3. 我的改动有没有违反 §0.1 的"绝不引入"清单？

回答清楚再动手。

---

## 11. 文档版本

| 字段 | 值 |
|---|---|
| 版本 | 1.0.0 |
| 状态 | Accepted |
| 最近更新 | 初版 |
| 维护人 | 项目所有者 + 所有写入本仓库的 Agent |

> 任何 Agent 修改本文件须在文件末尾的 CHANGELOG 追加一行：`vX.Y.Z — <date> — <agent> — <一句话变更>`

### CHANGELOG
- v1.0.0 — 初版 — 定义 Skill 形态、双子命令切分、Phase 路线图。
- v1.1.0 — 配置体系 §6.6 重写：三类配置分离、API Key 解析顺序、ASR Provider 抽象、`doctor.py` 自检契约；Workflow 中 ASR 从 OpenClaw 收回到本 Skill；新增 `infra/asr/`、`infra/secrets/`、`examples/` 目录。
- v1.2.0 — 新增 Dashscope (qwen3-asr-flash) ASR provider：拆分 `openai_compat.py` 与 `dashscope_qwen.py`，后者依赖官方 `dashscope` SDK 而非 httpx；改默认 provider 为 `dashscope_qwen`；补 SDK 陷阱清单与 OSS 上传风险。
