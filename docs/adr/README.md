# ADR — Architecture Decision Records

记录架构级决策的目的：让后来人（包括 AI Agent）知道**为什么**做这个选择，避免推倒重来。

## 文件命名

```
docs/adr/NNNN-<kebab-title>.md
```

例如：`0001-skill-form.md`、`0002-two-subcommand-split.md`。

## 模板

```markdown
# ADR-NNNN: <Title>

## Status
Accepted | Superseded by ADR-XXXX | Deprecated

## Context
为什么需要这个决策？背景、痛点、约束。

## Decision
选了什么。具体而明确。

## Consequences
- 利：...
- 弊：...
- 迁移成本：...

## Alternatives Considered
- **方案 A**：... 拒绝原因：...
- **方案 B**：... 拒绝原因：...
```

## 何时需要写 ADR

参见 [agent-collaboration.md](../agent-collaboration.md#触发-adr-的事件)。

## 当前已记录

（尚无正式 ADR 文件；下列为预留位）

- `0001-skill-form.md` — 选择 Anthropic Skill 形态而非独立服务
- `0002-two-subcommand-split.md` — 拆分 ingest / write_note 两个子命令
- `0003-jsonl-index.md` — 用 JSONL 单文件而非 sqlite
- `0004-asr-in-skill.md` — ASR 收回到本 Skill（非 host Agent）
- `0005-dashscope-separate-from-openai-compat.md` — Dashscope 独立适配器
- `0006-tikhub-as-default-downloader.md` — TikHub 作为多平台默认下载器
