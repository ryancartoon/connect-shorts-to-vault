# connected-shorts

> Short-video URL → structured Markdown note in your Obsidian vault.

## Overview

This Anthropic Skill (host-agnostic) downloads a short video, extracts audio, runs ASR (Alibaba Dashscope qwen3-asr-flash by default), and writes a structured Markdown note with frontmatter, wikilinks, and tags into an Obsidian vault.

**Three subcommands** (stateless, JSON over stdout):

1. `cshorts ingest` — downloads video + extracts audio + transcribes → JSON
2. `cshorts write-note` — takes structured JSON → writes Markdown + updates index
3. `cshorts run` — end-to-end single command (ingest → write-note, no LLM)

ASR is performed by this Skill; LLM summarization is left to the host Agent (or skipped with `cshorts run`).

## Quick start

```bash
uv sync
uv run cshorts doctor          # verify environment
uv run cshorts ingest --url "https://v.douyin.com/xxxxx"
```

## Subcommands

### `cshorts ingest`

**Input:**
```bash
uv run cshorts ingest --url <URL> [--work-dir <path>] [--no-asr]
```

**Output (stdout, single-line JSON):**
```json
{
  "ok": true,
  "metadata": {
    "platform": "douyin",
    "url": "https://...",
    "raw_url": "https://...",
    "video_id": "...",
    "title": "...",
    "author": "...",
    "duration_seconds": 60,
    "tags": [],
    "extra": {}
  },
  "video_path": "/tmp/.../video.mp4",
  "audio_path": "/tmp/.../audio.m4a",
  "transcript": {
    "text": "...",
    "language": "zh",
    "provider": "dashscope:qwen3-asr-flash",
    "duration_seconds": 60.0
  },
  "work_dir": "/tmp/...",
  "downloader": "douyin@..."
}
```

**Failure:**
```json
{"ok": false, "error": {"code": "NO_DOWNLOADER", "message": "...", "context": {}}}
```
Exit code non-zero; error JSON written to stderr.

**ASR failure handling:** If ASR fails after retries, `ok` is still `true` but `transcript` is `null` and `warnings` contains `"asr_failed: ..."`. The host Agent can decide to fall back to a metadata-only note.

### `cshorts write-note`

**Input:**
```bash
uv run cshorts write-note --payload <path-to-json> [--vault <path>] [--template <name>] [--dry-run]
```

Payload schema = `KnowledgeNote`:
```json
{
  "source": { ...VideoMetadata... },
  "transcript": "...",
  "summary": "...",
  "key_points": ["..."],
  "topics": ["Transformer", "AI Safety"],
  "auto_tags": ["ai", "ml"],
  "user_tags": ["read-later"],
  "related_notes": ["Attention Mechanism"],
  "ingested_at": "2024-05-27T10:00:00+00:00"
}
```

**Output (stdout):**
```json
{"ok": true, "note_path": ".../Shorts/slug.md", "was_update": false, "links_created": ["[[Transformer]]"]}
```

### `cshorts run`

**Input:**
```bash
uv run cshorts run --url <URL> [--work-dir <path>] [--output-dir <path>] [--no-asr]
```

**Output (stdout):**
```json
{"ok": true, "note_path": "/path/to/Notes/douyin_author/2026-06.md", "video_id": "..."}
```

Transcript is used as summary placeholder. No LLM processing — for quick ingestion or when host Agent doesn't need to post-process.

### `cshorts doctor`

**Input:**
```bash
uv run cshorts doctor [--print-config]
```

**Output:** Human-readable check list to stdout. Exit code 0 if all required checks pass.

## Typical workflow (host Agent perspective)

```
User sends URL
    │
    ▼
host Agent → cshorts ingest --url <URL>
    │         → receives { metadata, audio_path, transcript }
    ▼
host Agent LLM → summary / key_points / topics / tags
    │
    ▼
host Agent → cshorts write-note --payload note.json
    │         → receives { note_path, was_update }
    ▼
Reply to user: "已入库 ✅ <note_path>"
```

## Configuration

Copy `examples/config.example.toml` to `~/.config/connected-shorts/config.toml` and edit.

Set ASR API key via environment variable:
```bash
export CSHORTS_ASR__API_KEY=sk-xxxxxxxx
```

## Supported platforms

| Platform | Downloader | Status |
|---|---|---|
| Douyin (抖音) | jiji262/douyin-downloader | ✅ Phase 1 |
| Bilibili | yt-dlp | ✅ Phase 1 |
| YouTube Shorts | yt-dlp | ✅ Phase 1 (best-effort) |
| TikTok | yt-dlp | ✅ Phase 1 (best-effort) |
| Xiaohongshu | yt-dlp | ⚠️ best-effort |
| WeChat Channels | yt-dlp | ⚠️ best-effort |

## License

MIT
