# Architecture — connected-shorts

> 分层架构、数据流、核心抽象。本文档是 Agent.md §1 + §3 的展开。

## 分层架构（六边形 / Clean Architecture 简化版）

```
┌──────────────────────────────────────────────────────────────┐
│                  Skill Interface Layer                        │
│   SKILL.md  +  src/connected_shorts/cli/*.py  (host Agent 子命令入口)            │
│   职责：参数解析、JSON I/O、退出码、对外契约                  │
└──────────────────────────┬───────────────────────────────────┘
                           │ 调用
┌──────────────────────────▼───────────────────────────────────┐
│                  Application Layer (Use Cases)                │
│   src/connected_shorts/app/                                   │
│   职责：编排 use case（ingest_url、write_note、reindex）     │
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
│   - downloaders/ : tikhub、douyin、...                        │
│   - audio/       : ffmpeg 适配                                │
│   - asr/         : 多 Provider 实现                           │
│   - storage/     : obsidian_vault、jsonl_index               │
│   - process/     : subprocess 封装、重试、超时                │
└──────────────────────────────────────────────────────────────┘
```

**依赖方向**：Interface → App → Domain ← Infra（**Domain 不依赖任何外层**）。

## 数据流（单次 ingest）

```
[host Agent]
   │ 1. 调用: uv run cshorts ingest --url <URL>
   ▼
[cli/ingest.py]                                ── 解析参数、加载 config
   │ 2. ingest_url(url, vault, config) ──> 调 app 层
   ▼
[app/ingest_url.py]                            ── 编排 use case
   │
   ├─ 3. Downloader.resolve(url)  ──────────> 选择适配器
   │      └─> infra/downloaders/tikhub.py 调 TikHub API
   │          产出: RawDownload { video_path, metadata, ... }
   │
   ├─ 4. AudioExtractor.extract(video_path)  ── ffmpeg 抽 .m4a
   │      产出: AudioFile
   │
   ├─ 5. ASR Provider 转写（如配置）
   │      产出: Transcript
   │
   ▼
[stdout JSON]  { metadata, video_path, audio_path, transcript, work_dir, downloader }
```

**关键设计点**：
- 本 Skill 由**两个独立子命令**组成：`ingest`（下载 + 抽音频）和 `write_note`（生成 Markdown）。
- 中间的 ASR（语音→文本）由本项目直接完成；LLM 摘要/分类由 **host Agent 编排**，不属于本项目。
- 两个子命令之间通过 **JSON over stdout** 通信，互相不持有状态。

## 为什么这样切？

| 决策 | 原因 |
|---|---|
| 切成两条独立子命令而非一条端到端 | host Agent 是编排者，让它"插手"中间步骤就是它的本职。一条端到端命令会把 LLM 调用塞到本项目里，违反职责边界。 |
| Domain 零依赖 | 未来加任何平台、任何存储后端都不动 domain，长期演进的成本中心被锁死。 |
| 用 Protocol 而非 ABC | Python 3.12 的结构化子类型更轻，测试时随便 `class FakeDownloader: ...` 即可，无需继承。 |
| 子进程包装下载器 | 独立 CLI 项目，硬集成会污染依赖树。子进程隔离 + 超时 + 重试是最稳的方案。 |

## Pipeline（其实没有 pipeline）

由于"不需要队列、不需要任务系统"是明确决策，**不要**造 `Pipeline` / `Stage` / `Task` 类。
两个 use case 就是两个普通 async 函数：

```python
# app/ingest_url.py
async def ingest_url(url: str, *, config: Config, no_asr: bool = False) -> dict[str, Any]: ...

# app/write_note.py
async def write_note(note: KnowledgeNote, *, config: Config) -> dict[str, Any]: ...
```

如果未来真的需要批处理，用 `asyncio.TaskGroup`（3.11+）足够，不要引入框架。