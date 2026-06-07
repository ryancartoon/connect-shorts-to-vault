# Workflow — connected-shorts

> CLI 子命令契约（**稳定**，破坏性变更需 ADR）。
>
> 统一入口：`cshorts <subcommand> [...]`。

## 端到端（host Agent 视角）

```
用户 → Bot 发送 https://v.douyin.com/xxx
        │
        ▼
   host Agent 收到 URL，调度 connected-shorts skill
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ Step A — connected-shorts: ingest                          │
│   $ uv run cshorts ingest --url <URL>                       │
│   内部依次：下载 → ffmpeg 抽音频 → ASR Provider 转写       │
│   产物（stdout JSON）：                                     │
│     { metadata, video_path, audio_path, transcript, ... }  │
└───────────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ Step B — host Agent 自己：LLM 提炼                           │
│   把 metadata + transcript 喂给 host Agent 的 LLM            │
│   得到结构化结果：summary / key_points / topics / tags     │
└───────────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ Step C — connected-shorts: write-note                      │
│   $ uv run cshorts write-note --payload note.json           │
│   产物：                                                   │
│     - <vault>/Shorts/<slug>.md                             │
│     - <vault>/.connected-shorts/index.jsonl                │
│     - 双链刷新（topics → [[Topic]]）                       │
│   stdout JSON： { note_path, was_update }                  │
└───────────────────────────────────────────────────────────┘
        │
        ▼
   host Agent 把 note_path 回复给用户："已入库 ✅"
```

## 子命令契约

### `cshorts ingest`（`src/connected_shorts/cli/ingest.py`）

**入参**
```
--url <str>                必填
[--platform <str>]         强制平台；省略则自动检测
[--work-dir <path>]        覆盖工作目录
[--no-asr]                 仅下载，跳过 ASR（调试用）
```

**出参**（stdout，单行 JSON）：
```json
{
  "ok": true,
  "metadata": {
    "platform": "douyin",
    "url": "https://...",
    "raw_url": "https://v.douyin.com/xxx",
    "video_id": "7647505837217131505",
    "title": "...",
    "author": "...",
    "duration_seconds": 34,
    "tags": []
  },
  "video_path": "/path/to/video.mp4",
  "audio_path": "/path/to/audio.m4a",
  "transcript": {
    "text": "...",
    "language": "zh",
    "provider": "dashscope:qwen3-asr-flash",
    "segments": [],
    "duration_seconds": 34.41
  },
  "work_dir": "/path/to/work",
  "downloader": "tikhub@2.1.1"
}
```

**失败**：退出码非 0 + stderr 写：
```json
{"ok": false, "error": {"code": "DOWNLOAD_FAILED", "message": "...", "context": {}}}
```

**ASR 失败处理**：若 `--no-asr` 或 ASR 失败重试用尽 → 仍返回 `ok:true`，但 `transcript=null`，并在 `warnings: ["asr_failed: ..."]` 中报告。host Agent 决定是否退化为"仅元数据笔记"。

### `cshorts write-note`（`src/connected_shorts/cli/write_note.py`）

**入参**
```
--payload <path>           必填，KnowledgeNote JSON 文件
[--vault <path>]           覆盖 vault 路径
[--template <name>]        覆盖模板
[--dry-run]                只渲染不写入
```

**payload schema** = `KnowledgeNote` 的 JSON 形式。

**出参**：
```json
{ "ok": true, "note_path": "...", "was_update": false, "links_created": ["[[Transformer]]"] }
```

### `cshorts doctor`

环境自检。`--install`、`--print-config`、`--write-default` 子能力见 [configuration.md](./configuration.md)。

### `cshorts reindex`

扫描 vault，重建 jsonl 索引，修复孤儿链接。Phase 2 完整实现。

### `cshorts run`（`src/connected_shorts/cli/run.py`）

端到端单命令：download → audio → ASR → write-note，无需 host Agent 做 LLM 处理。
transcript 直接作为 summary placeholder。

**入参**
```
--url <str>                必填
[--platform <str>]         强制平台；省略则自动检测
[--work-dir <path>]        覆盖工作目录
[--output-dir <path>]      覆盖输出目录
[--no-asr]                 仅下载，跳过 ASR（调试用）
```

**出参**（stdout，单行 JSON）：
```json
{
  "ok": true,
  "note_path": "/path/to/Notes/douyin_author/2026-06.md",
  "video_id": "7647505837217131505"
}
```

**失败**：退出码非 0 + stderr 写：
```json
{"ok": false, "error": {"code": "...", "message": "...", "context": {}}}
```

## 失败模式与重试策略

| 阶段 | 失败类型 | 策略 |
|---|---|---|
| URL 路由 | 无适配器匹配 | 立即失败，错误码 `NO_DOWNLOADER` |
| 下载子进程 | 超时（默认 120s） | 重试 2 次，指数退避 2s/8s |
| 下载子进程 | 子进程非 0 退出 | 1 次重试，附带原始 stderr 上报 |
| ffmpeg | 编解码错误 | 不重试，立即失败 |
| ASR | 限流 / 网络 | 按 `AsrRetryConfig` 重试（默认 3 次） |
| ASR | 重试用尽 | 不阻塞，`transcript=null` + `warnings` |
| 写文件 | 目标已存在且哈希一致 | 视作幂等成功，`was_update=false` |
| 写文件 | 目标已存在但内容不同 | 默认覆盖 + 写 `.bak`；`--no-overwrite` 时失败 |
