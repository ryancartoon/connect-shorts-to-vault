# Tech Choices — connected-shorts

> 技术选型表 + 拒绝的选型。

## 当前阶段选型表

| 类别 | 选择 | 版本 | 理由 | 何时换 |
|---|---|---|---|---|
| 包管理 | **uv** | 最新 | 用户要求；比 poetry/pdm 快一个数量级 | 不换 |
| Python | **3.12+** | 3.12 | TaskGroup、PEP 695 泛型、性能、`Self` 类型 | 3.13 稳定后升 |
| 数据建模 | **pydantic v2** | ≥2.7 | 跨边界类型安全、JSON 序列化、配置一站式 | 不换 |
| 配置 | **pydantic-settings** | ≥2.2 | 与 pydantic 同源，env / `.env` / TOML 统一 | 不换 |
| 异步子进程 | **asyncio.subprocess**（stdlib） | — | 唯一的子进程调用场景，无需第三方 | 不换 |
| HTTP | **httpx** | ≥0.27 | 仅 infra/downloaders 与 ASR OpenAI 兼容组用 | 不换 |
| 模板 | **Jinja2** | ≥3.1 | Markdown 模板渲染事实标准 | 不换 |
| 日志 | **structlog** | ≥24 | 结构化日志、JSON 输出适合被 host Agent 采集 | 不换 |
| CLI | **typer** | ≥0.12 | 自动 `--help`、类型驱动 | 不换 |
| 索引 | **JSONL 文件** | stdlib | 单用户 K 级数据足够，零依赖、Git 可读 | 数据破 10 万条换 sqlite |
| 视频下载（多平台） | **TikHub-API-Python-SDK** | ≥2.1 | 一个 API 覆盖 douyin/tiktok/xhs/instagram/twitter/youtube/kuaishou/weibo | API 不可用时降级 |
| 视频下载（抖音备选） | **jiji262/douyin-downloader** | 子进程 | TikHub fallback | 抖音改版严重时切 yt-dlp |
| 视频下载（通用兜底） | **yt-dlp** | 子进程 | B 站 / YouTube Shorts / 小红书部分支持 | 不换 |
| ASR — OpenAI 兼容族 | **httpx** | 同上 | openai/groq/siliconflow 共用 | 不换 |
| ASR — Dashscope | **dashscope SDK** | ≥1.20 | 非 OpenAI 兼容；SDK 处理 OSS 上传 | 不换 |
| Secrets 取数 | **stdlib `subprocess`** + macOS `security` | — | Keychain / 1Password CLI / pass 均走 `*_API_KEY_CMD` 接口 | 不换 |
| TOML 解析 | **stdlib `tomllib`** | 3.11+ | Python 内置，无需 `tomli` | 不换 |
| 音频抽取 | **ffmpeg** | 子进程 | 事实标准 | 不换 |
| 测试 | **pytest + pytest-asyncio** | — | — | 不换 |
| Lint / Format | **ruff** | 最新 | 一个工具搞定 flake8+isort+black+pyupgrade | 不换 |
| 类型检查 | **mypy** strict | 最新 | domain 层强约束 | 评估 ty / pyright 后可换 |

## 现在不引入但**预留接口**的能力

| 能力 | 预留方式 | 触发条件 |
|---|---|---|
| 向量检索 | `domain/protocols.py` 留 `class Embedder(Protocol)` 与 `class VectorStore(Protocol)` 占位 | 笔记数 > 500 且 host Agent 自身 RAG 能力不够 |
| 知识图谱 | 双链已天然提供（topics → `[[Topic]]`） | 用户主动需要可视化时 |
| 多用户 | `Config.vault_path` 改成 `Config.profiles: dict[str, ProfileConfig]` | 出现第 2 个用户 |
| 任务队列 | 仅当 ingest 触发频率 > 10/min 且阻塞用户 | 目前完全用不到 |

## 显式拒绝的选型（以及原因）

| 拒绝 | 原因 |
|---|---|
| LangChain / LlamaIndex | 把简单的事情复杂化；本项目压根不调 LLM |
| Celery / RQ | 单用户、单链路、同步执行，引入队列 = 引入运维负担 |
| SQLAlchemy / Django ORM | JSONL 索引 + 文件系统就是数据库，且 Git 友好 |
| Poetry / PDM | uv 已胜出，不要混栈 |
| `requirements.txt` | 用户明令禁止 |
| 自实现 ASR / Whisper | 违反职责边界；外部 Provider 已够用 |
| 自实现 OSS 上传 | dashscope SDK 已封装；自己写 = 重复造轮子 |
