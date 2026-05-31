# connected-shorts

OpenClaw Skill: share a short-video URL → get a structured Markdown note in your Obsidian vault.

> 👉 **For agents:** all architectural and contribution rules live in [`Agent.md`](./Agent.md). Read it before touching code.

## What it does

```
URL  →  download  →  extract audio  →  ASR (qwen3-asr-flash)
                                              ↓
                          (OpenClaw runs LLM summarization)
                                              ↓
                            Markdown in your Obsidian vault
```

## Quick start

```bash
# 1. Install
uv sync

# 2. Configure
mkdir -p ~/.openclaw/skills/connected-shorts
cp examples/config.example.toml ~/.openclaw/skills/connected-shorts/config.toml
$EDITOR ~/.openclaw/skills/connected-shorts/config.toml

# 3. Set your ASR API key (default provider: Alibaba Dashscope)
export CSHORTS_ASR__API_KEY=sk-xxxxxxxx

# 4. Self-check
uv run cshorts-doctor

# 5. Ingest something
uv run cshorts-ingest --url "https://v.douyin.com/xxxxxx/"
```

## Status

Phase 1 (MVP) — skeleton only. See `Agent.md` §8 for the roadmap.

## License

MIT
