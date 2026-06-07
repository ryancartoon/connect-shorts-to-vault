# connected-shorts

CLI Tool / Anthropic Skill: share a short-video URL → get a structured Markdown note in your Obsidian vault.

> 👉 **For agents:** all architectural and contribution rules live in [`Agent.md`](./Agent.md). Read it before touching code.

## What it does

```
URL  →  download  →  extract audio  →  ASR (qwen3-asr-flash)
                                              ↓
                           (host Agent runs LLM summarization)
                                              ↓
                            Markdown in your Obsidian vault
```

## Quick start

```bash
# 1. Install
uv sync

# 2. Configure
mkdir -p ~/.config/connected-shorts
cp examples/config.example.toml ~/.config/connected-shorts/config.toml
$EDITOR ~/.config/connected-shorts/config.toml

# 3. Set your ASR API key (default provider: Alibaba Dashscope)
export CSHORTS_ASR__API_KEY=sk-xxxxxxxx

# 4. Self-check
uv run cshorts doctor

# 5. Ingest something (with LLM summarization by host Agent)
uv run cshorts ingest --url "https://v.douyin.com/xxxxxx/"

# Or, end-to-end without LLM (transcript as summary placeholder)
uv run cshorts run --url "https://v.douyin.com/xxxxxx/"
```

## Subcommands

| Command | Description |
|---|---|
| `cshorts ingest` | Download + extract audio + ASR → JSON (for host Agent LLM processing) |
| `cshorts write-note` | Write KnowledgeNote JSON → Markdown + index |
| `cshorts run` | End-to-end single command (no LLM) |
| `cshorts doctor` | Environment self-check |
| `cshorts reindex` | Rebuild JSONL index (Phase 2) |

## Status

Phase 1 (MVP) — complete. See `Agent.md` §8 for the roadmap.

## License

MIT
