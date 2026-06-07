# connected-shorts - Claude Code 项目指南

> 本文档帮助 Claude Code 理解本项目的架构、规范和开发流程。
> 任何开发工作前请务必阅读 **Agent.md**——它是项目门户，详细规范分散在 `docs/` 下。

## 项目身份

**项目名**: connected-shorts  
**形态**: CLI Tool / Anthropic Skill  
**核心职责**: 短视频 URL → 下载 → 提取音频 → ASR → Obsidian 结构化笔记  
**语言**: Python 3.12+  
**包管理**: uv + pyproject.toml（禁止 requirements.txt/poetry/pipenv）

### 绝对不能引入的东西

在 Phase 1/2 阶段，禁止引入：
- ❌ FastAPI/Flask 等 Web 框架
- ❌ Celery/RQ 等任务队列
- ❌ Redis/PostgreSQL 等外部依赖服务
- ❌ LangChain/LlamaIndex/Haystack
- ❌ 任何 LLM SDK（OpenAI chat completions 等）——LLM 由 host Agent 负责
- ❌ 向量数据库（Phase 4 前不需要）
- ❌ 常驻进程/Daemon/Watcher

## 目录结构

```
connected-shorts/
├── Agent.md                          # 【必读】门户文档，详细规范指向 docs/
├── SKILL.md                          # Anthropic Skill 入口定义
├── docs/                             # 详细规范（架构/配置/契约/规范/路线图）
│   ├── architecture.md
│   ├── configuration.md
│   ├── workflow.md
│   ├── conventions.md
│   ├── tech-choices.md
│   ├── agent-collaboration.md
│   ├── roadmap.md
│   └── risks.md
├── pyproject.toml                    # uv 项目配置（唯一依赖来源）
├── ruff.toml                         # lint/format 配置
├── src/connected_shorts/
│   ├── __init__.py
│   ├── config.py                     # 统一配置（pydantic-settings）
│   ├── errors.py                     # 自定义异常基类
│   ├── logging_setup.py              # structlog 配置
│   ├── cli/                          # Skill 子命令入口（薄壳层）
│   │   ├── main.py                   # cshorts - 根入口，挂载所有子命令
│   │   ├── ingest.py                 # cshorts ingest - 下载+抽音频+ASR
│   │   ├── write_note.py             # cshorts write-note - 写 Markdown
│   │   ├── run.py                    # cshorts run - 端到端（无 LLM）
│   │   ├── reindex.py                # cshorts reindex - 重建索引
│   │   └── doctor.py                 # cshorts doctor - 环境自检
│   ├── app/                          # Use Case 层（纯函数编排）
│   │   ├── ingest_url.py             # 核心：URL 下载流转
│   │   ├── write_note.py             # 核心：笔记写入逻辑
│   │   └── run_url.py                # 核心：端到端流转（ingest → write-note）
│   ├── domain/                       # 【核心】领域层（零外部依赖）
│   │   ├── schemas.py                # Pydantic 模型定义
│   │   ├── protocols.py              # 协议定义（结构子类型，非 ABC）
│   │   ├── templates.py              # Jinja2 模板渲染
│   │   ├── ids.py                    # ID/slug 生成
│   │   └── links.py                  # 双链解析
│   └── infra/                        # 基础设施层（适配器）
│       ├── downloaders/              # 下载器实现
│       │   ├── base.py               # 下载器基类
│       │   ├── router.py             # URL -> 下载器路由
│       │   ├── _registry.py          # 默认下载器注册
│       │   ├── douyin.py             # Douyin 下载器
│       │   └── ytdlp.py              # yt-dlp 通用下载器
│       ├── audio/                    # 音频处理
│       │   ├── ffmpeg.py             # ffmpeg 抽音频
│       │   └── chunker.py            # 大音频切片
│       ├── asr/                      # ASR 提供者
│       │   ├── base.py               # ASR 基类
│       │   ├── openai_compat.py      # OpenAI 兼容基类
│       │   ├── openai_whisper.py     # OpenAI Whisper
│       │   ├── groq_whisper.py       # Groq Whisper
│       │   ├── siliconflow_whisper.py # SiliconFlow Whisper
│       │   ├── dashscope_qwen.py     # 阿里 Dashscope Qwen（官方 SDK）
│       ├── secrets/                  # 密钥解析
│       │   ├── resolver.py           # 密钥解析链
│       │   └── keychain.py           # macOS Keychain 封装
│       ├── storage/                  # 存储实现
│       │   ├── obsidian.py           # Obsidian Vault 写入
│       │   └── index_jsonl.py        # JSONL 索引实现
│       ├── process/                  # 进程封装
│       │   ├── runner.py             # async 子进程运行器
│       │   └── retry.py              # 指数退避重试
│       └── __init__.py
├── templates/                        # Markdown 模板
├── tests/                            # 测试
│   ├── domain/                       # 领域层单测
│   ├── app/                          # Use Case 测试
│   ├── infra/                        # 基础设施测试（标记 integration）
│   └── conftest.py                   # pytest fixtures
└── examples/                         # 配置示例
```

## 架构原则（严格遵守）

### 分层架构（六边形架构简化版）

**依赖方向**: Interface → App → Domain ← Infra  
**Domain 层零外部依赖**（除 pydantic/stdlib）

| 层 | 职责 | 可依赖 | 示例 |
|---|---|---|---|
| **CLI** | 参数解析、JSON I/O、退出码 | App, Config | `cli/ingest.py` |
| **App** | Use Case 编排、纯函数 | Domain, Config | `app/ingest_url.py` |
| **Domain** | 核心模型、协议、纯逻辑 | 仅 stdlib + pydantic | `domain/schemas.py` |
| **Infra** | 外部系统适配器 | Domain, Config | `infra/downloaders/douyin.py` |

### 关键设计决策

1. **双子命令设计**: `ingest` 和 `write_note` 分离
   - `cshorts ingest`: URL → 视频 → 音频 → 中间 JSON
   - 中间留给 host Agent 做 LLM 处理
   - `cshorts write-note`: 结构化结果 → Obsidian 笔记

2. **Protocol 而非 ABC**: 使用 `@runtime_checkable` Protocol，测试时轻松造 Fake

3. **配置分离**:
   - Secrets: 环境变量 → _CMD → Keychain → secrets.env
   - 用户偏好: `~/.config/connected-shorts/config.toml`
   - 出厂默认: 代码默认值

4. **索引**: JSONL 单文件（Phase 1/2 够用），未来可迁 SQLite

## 开发规范

### 代码检查流程

提交前必须运行：
```bash
uv run pytest tests/ -q                      # 测试通过
uv run ruff check . && uv run ruff format .  # lint & format
uv run mypy src                               # 类型检查
```

### Typing 规范

- 全局开启 `from __future__ import annotations`
- Domain/App 层：**mypy --strict** 必须通过
- Infra 层：`strict-optional = false`（放宽）
- 公共 API 必须完整 type hints
- 使用 PEP 695 语法：`def f[T](x: T) -> T: ...`
- 禁止 `Any`，除非紧贴 JSON 边界且加 `# noqa: ANN401` 注释

### 测试规范

- **单测** (tests/domain, tests/app): 禁用网络/文件系统，用 Fake/Mock
- **集成测试** (tests/infra): 标记 `@pytest.mark.integration`，CI 默认跳过
- 每个 Downloader 实现必须跑契约测试

### Git 规范

- 分支: `main`（保护）+ feature 分支
- Commit: Conventional Commits
  - `feat: xxx`
  - `fix: xxx`
  - `refactor: xxx`
  - `docs: xxx`
  - `test: xxx`
  - `chore: xxx`
- 每个 PR ≤ 400 行 diff（超出请拆）
- 破坏 CLI 契约的改动 → 必须先写 ADR

### 日志规范

- 所有日志用 `structlog`，输出 JSON
- 写 stderr（stdout 留给 host Agent 协议 JSON）
- 事件名用 `dot.case`，键值用 `snake_case`
- 禁止把 transcript/大字段当日志值

```python
import structlog
log = structlog.get_logger(__name__)
log.info("ingest.download.start", url=url, downloader=downloader.name)
```

## 关键文件速查

| 文件 | 用途 |
|---|---|
| **Agent.md** | 【必读】项目门户：身份、目录结构、关键文件速查、指向 docs/ |
| **docs/architecture.md** | 分层架构、数据流 |
| **docs/protocols-and-schemas.md** | 核心 Schema 与 Protocol 完整定义 |
| **docs/workflow.md** | CLI 子命令 JSON 契约 |
| **docs/configuration.md** | 配置体系、Secrets、ASR Provider 抽象 |
| **docs/conventions.md** | typing/lint/test/log/git 规范、LLM 行为准则 |
| **docs/tech-choices.md** | 技术选型表 + 拒绝清单 |
| **docs/agent-collaboration.md** | 模块边界、ADR、Task 拆分 |
| **docs/roadmap.md** | Phase 1-5 |
| **docs/risks.md** | 风险与缓解 |
| **SKILL.md** | Anthropic Skill 定义（host-agnostic），子命令契约 |
| **domain/schemas.py** | 核心数据模型：VideoMetadata, RawDownload, KnowledgeNote |
| **domain/protocols.py** | 核心协议：Downloader, AudioExtractor, AsrProvider, KnowledgeWriter, Index |
| **app/ingest_url.py** | 主用例：URL 下载流转 |
| **config.py** | 统一配置加载 |
| **pyproject.toml** | 依赖管理、scripts 入口 |
| **ruff.toml** | lint/format 配置 |

## 演进路线图（Phase 1 → 5）

### Phase 1: MVP 闭环 ✅
- 项目骨架、完整分层、Douyin/yt-dlp 下载器、ASR 多 Provider、Obsidian 写入

### Phase 2: 平台广度 + 体验打磨
- TikTok/小红书/视频号支持
- 增量更新（同 URL 二次入库检测内容变化）
- 双链智能化（自动创建 Topic stub 笔记）
- 更多模板
- `cshorts reindex` 重建索引

### Phase 3: 检索接口（按需）
- `cshorts search` BM25 检索
- 输出 JSON 给 host Agent 做 rerank

### Phase 4: 向量化/RAG（按需）
- Embedder 协议
- Chroma 向量存储
- `cshorts build-vectors` / `cshorts search-vectors`

### Phase 5: Personal AI Learning System
- 知识图谱可视化
- 学习分析
- 主动复习提醒
- 多模态（截帧/OCR/字幕原始时间轴）

## 常见陷阱

1. **不要引入 LangChain/LlamaIndex**——本项目职责是工具集+ASR 适配，LLM 由 host Agent 负责
2. **不要把配置写死**——用 config.py + pydantic-settings
3. **不要在 Domain 层加 I/O**——保持纯逻辑，可测试
4. **不要破坏 CLI 契约**——`cshorts ingest` / `cshorts write-note` 的 JSON 输出格式稳定是 host Agent 集成的关键
5. **不要提交 secrets**——密钥永远走环境变量/Keychain，config.toml 只存非敏感配置

## 新功能开发流程

1. **阅读 Agent.md 相关章节**——确认不违反架构原则
2. **从 Domain 层开始**（如果需要新模型/协议）
3. **写 Infra 适配器**（实现 Protocol）
4. **写 App 层用例**（编排）
5. **写 CLI 入口**（如果需要新子命令）
6. **测试通过** → lint/format/mypy 通过
7. **更新文档**（Agent.md/SKILL.md/README.md 如有必要）

## 记住

> **Agent.md 是权威**——任何与 Agent.md 冲突的代码/注释/文档以 Agent.md 为准。
> 修改 Agent.md 中明确约定的结构/接口/规范时，必须同步更新 Agent.md。

# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
