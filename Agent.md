# Agent.md — connected-shorts

> 本文件是 AI Agent 在本仓库进行长期协作开发时的**门户**。> 详细规范分布在 `docs/` 下；本文件只提供项目身份、刚需信息和指针。
> 任何与本文档冲突的代码、注释、README 都以本文档及其指向的 docs 为准。

---

## 项目身份

| Key | Value |
|---|---|
| **项目名** | `connected-shorts` |
| **形态** | **CLI Tool**，遵循 [Anthropic Skills 标准](https://docs.anthropic.com/en/docs/skills)（`SKILL.md` + 子命令脚本） |
| **定位** | **工具包 + 轻量 ASR 适配层**。LLM 编排由 host Agent 负责，ASR 由本项目通过可插拔 Provider 直接调第三方 API。 |
| **职责边界** | 输入：一个短视频 URL。输出：一份写入本地 Obsidian Vault 的结构化 Markdown 笔记。中间产物：transcript。 |
| **非职责** | ❌ 不做 LLM 调用 ❌ 不做 RAG ❌ 不做 Embedding ❌ 不做向量库 ❌ 不做队列/Web 服务 |
| **触发方** | 任何支持子进程调用的 host（OpenClaw / nanobot / hermes / cron / 用户手敲） |
| **运行模型** | 同步、单次执行、纯函数式。一次调用 = 一条 URL = 一篇 Markdown。 |
| **语言** | Python 3.12+ |
| **包管理** | `uv` + `pyproject.toml`（禁用 `requirements.txt`、`poetry`、`pipenv`） |

## Host-Agnostic 设计

本项目**不绑定任何特定 host**。所有 host 接入方式一致：

1. **环境变量注入**：host 从自己的 secrets store 读取，注入子进程 env（`CSHORTS_ASR__API_KEY` 等）
2. **配置文件**：标准 XDG 路径（`~/.config/connected-shorts/config.toml`）或项目根 `config.toml`
3. **协议输出**：stdout 单行 JSON（host 解析），stderr 日志（人类可读）

详见 [docs/configuration.md](docs/configuration.md)。

## 绝对不能引入的东西

在 Phase 1/2 阶段，引入下列任何一项前**必须**在 PR 描述里说明：① 为什么 CLI 形态满足不了；② 是否能下放给 host Agent。

- ❌ FastAPI / Flask / 任何 Web 框架
- ❌ Celery / RQ / Dramatiq / 任务队列
- ❌ Redis / PostgreSQL / 任何外部依赖服务
- ❌ LangChain / LlamaIndex / Haystack
- ❌ 任何 LLM SDK（OpenAI chat completions、anthropic、litellm 的 LLM 路由）
- ❌ 任何向量数据库 / Embedding 模型（Phase 4 前都不需要）
- ❌ 常驻进程 / Daemon / Watcher
- ⚠️ ASR 客户端允许引入，但必须通过 `AsrProvider` 协议封装

已批准 ASR 依赖：`dashscope`（阿里通义千问 ASR，唯一默认 provider）、`tikhub`（视频下载多平台 API）。
未来扩展 ASR provider：继承 `base.py:BaseAsrProvider`，实现 `_do_transcribe`，在 `app/ingest_url.py` 工厂注册即可。

---

## 目录结构

```
connected-shorts/
├── Agent.md                       ← 本文件（门户）
├── SKILL.md                       ← Anthropic Skills 标准定义（host 通用）
├── README.md                      ← 给人看的简介
├── CLAUDE.md                      ← Claude Code 专属指南（指向本文件）
├── pyproject.toml                 ← uv 管理，PEP 621
├── ruff.toml                      ← lint + format 配置
│
├── docs/                          ← 详细规范
│   ├── architecture.md            ← 分层、数据流、Why
│   ├── protocols-and-schemas.md   ← 核心 Schema 与 Protocol
│   ├── workflow.md                ← CLI 契约（稳定）
│   ├── configuration.md           ← 配置体系（必读）
│   ├── conventions.md             ← 开发规范（typing/lint/test/log/git）
│   ├── tech-choices.md            ← 选型表
│   ├── agent-collaboration.md     ← Agent 协作规范
│   ├── roadmap.md                 ← Phase 1-5 路线图
│   ├── risks.md                   ← 风险与替代方案
│   └── adr/                       ← Architecture Decision Records
│
├── src/connected_shorts/
│   ├── cli/                       ← Skill 子命令入口（薄壳）
│   ├── domain/                    ← 核心模型与协议（零外部依赖）
│   ├── app/                       ← Use cases（编排，纯函数式）
│   ├── infra/                     ← 适配器实现
│   │   ├── downloaders/           ← tikhub / douyin / ytdlp
│   │   ├── audio/                 ← ffmpeg
│   │   ├── asr/                   ← dashscope（默认）；扩展新 provider 继承 base.py 即可
│   │   ├── secrets/               ← 密钥解析链
│   │   ├── storage/               ← obsidian / index_jsonl
│   │   └── process/               ← 子进程封装 + 重试
│   ├── config.py                  ← pydantic-settings 统一入口
│   ├── errors.py                  ← 异常基类
│   └── logging_setup.py           ← structlog 配置
│
├── templates/                     ← Markdown 模板（用户可改）
├── examples/                      ← 配置示例
└── tests/
```

### 命名约定

- 模块用 `snake_case`，类用 `PascalCase`，常量 `UPPER_SNAKE`。
- `protocols.py` 里的协议命名 = 角色名（`Downloader`、`KnowledgeWriter`），**不带 `I` 前缀**。
- 适配器命名 = 实现技术名（`TikHubDownloader`、`DouyinDownloader`、`ObsidianVaultWriter`）。
- 一个文件一个核心导出，最多 300 行；超 300 行视作拆分信号。

---

## 关键文件速查

| 我要找 ... | 去 ... |
|---|---|
| 项目分层、数据流图 | [`docs/architecture.md`](docs/architecture.md) |
| `VideoMetadata` / `Protocol` 定义 | [`docs/protocols-and-schemas.md`](docs/protocols-and-schemas.md) |
| `cshorts ingest` 的 JSON 输出格式 | [`docs/workflow.md`](docs/workflow.md) |
| 怎么放 API Key、怎么配 vault 路径 | [`docs/configuration.md`](docs/configuration.md) |
| 提交前要跑什么命令 | [`docs/conventions.md`](docs/conventions.md) |
| 为什么选 uv / structlog / TikHub | [`docs/tech-choices.md`](docs/tech-choices.md) |
| 我（AI）要改哪一层、不能动什么 | [`docs/agent-collaboration.md`](docs/agent-collaboration.md) |
| Phase 2/3/4 在做什么 | [`docs/roadmap.md`](docs/roadmap.md) |
| 已知风险与缓解 | [`docs/risks.md`](docs/risks.md) |
| 为什么过去这样决策 | [`docs/adr/`](docs/adr/) |

## 依赖方向（必记）

**Interface → App → Domain ← Infra**

Domain 层零外部依赖。详见 [architecture.md](docs/architecture.md)。

## CLI 契约（一句话）

统一入口：`cshorts <subcommand> [...]`。

- `cshorts ingest --url <URL>` → 下载 + 抽音频 + ASR → stdout 单行 JSON
- `cshorts write-note --payload <json>` → 写入 vault → stdout 单行 JSON
- `cshorts run --url <URL>` → 端到端单命令（ingest → write-note，无 LLM）
- `cshorts doctor` → 环境自检
- `cshorts reindex` → 重建 JSONL 索引（Phase 2）

完整入参/出参 JSON Schema → [workflow.md](docs/workflow.md)。

---

## 快速上手

```bash
# 1. 装依赖
uv sync --all-extras

# 2. 自检
uv run cshorts doctor

# 3. 跑单测
uv run pytest tests/ -q

# 4. 真实下载一条
uv run cshorts ingest --url "https://v.douyin.com/xxxxxx/"

# 5. 模拟 host 回填后写笔记
uv run cshorts write-note --payload tests/fixtures/sample_payload.json
```

**在你写任何代码之前，先回答自己 3 个问题**：

1. 我要改的东西属于哪一层？（domain / app / infra / cli / templates）
2. 我是否需要修改任何 schema 或 CLI 契约？（如果是 → 先写 ADR）
3. 我的改动有没有违反"绝对不能引入"清单？

回答清楚再动手。

---

## 文档版本

| 字段 | 值 |
|---|---|
| 版本 | 2.1.0 |
| 状态 | Accepted |
| 维护人 | 项目所有者 + 所有写入本仓库的 Agent |

修改本文件须在末尾 CHANGELOG 追加一行：`vX.Y.Z — <date> — <agent> — <一句话变更>`。

### CHANGELOG

- v1.0.0 — 初版 — 定义 Skill 形态、双子命令切分、Phase 路线图。
- v1.1.0 — 配置体系 §6.6 重写：三类配置分离、API Key 解析顺序、ASR Provider 抽象、`doctor.py` 自检契约。
- v1.2.0 — 新增 Dashscope (qwen3-asr-flash) ASR provider，独立适配器与 SDK 陷阱清单。
- v1.3.0 — 整合 CLAUDE.md LLM 行为准则。
- v2.0.0 — 拆分文档（Agent.md → 门户，docs/ 详细规范）；host-agnostic 化配置系统（XDG 标准 + 项目根支持）。
- v2.1.0 — CLI 统一入口 `cshorts <subcommand>`，替代旧的 `cshorts-ingest` / `cshorts-write-note` / `cshorts-doctor` / `cshorts-reindex` 多个 entry points。
