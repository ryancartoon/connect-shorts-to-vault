# Configuration — connected-shorts

> 配置是这个项目最容易"长歪"的部分（路径散落、key 泄漏、不同 host 调不通）。本节是**强约定**。

## 定位

connected-shorts 是一个 **host-agnostic CLI Tool**。配置系统支持任何 Agent host（OpenClaw / nanobot / hermes / cron / 用户手敲），**不绑定任何特定 host**。所有 host 接入方式一致：通过环境变量注入。

## 三类配置 + 三个来源

把配置切成三类，**绝不混用**：

| 类别 | 内容举例 | 推荐来源 | 是否进 Git |
|---|---|---|---|
| **A. Secrets**（密钥） | ASR API key、TikHub API key | 环境变量 / Keychain | ❌ 绝不 |
| **B. User Preferences**（用户偏好） | Vault 路径、模板选择、ASR provider | `config.toml` | ❌ 不进项目仓库 |
| **C. Defaults**（出厂默认） | 重试次数、子进程超时基线 | 代码里的 `Config` 默认值 | ✅ 进 |

## 配置加载顺序（按优先级，高 → 低覆盖）

### 配置项（pydantic-settings 管）

```
1. CLI 显式参数         （--vault, --config 等，最高优先级）
2. 环境变量             CSHORTS_*                        （host 注入接口）
3. env_file             ./.env  +  ./secrets.env          （开发场景）
4. TOML 文件，按顺序：
     a. $CSHORTS_CONFIG_PATH 指定文件                    （显式覆盖）
     b. ./config.toml  +  向上递归至 .git 目录            （项目级）
     c. $XDG_CONFIG_HOME/connected-shorts/config.toml    （用户级，默认 ~/.config/...）
5. pydantic Field 默认值                               （代码内保底）
```

**说明**：
- `env_file` 同时读取 `.env` 和 `secrets.env`（项目根），后者作为 development fallback
- `XDG_CONFIG_HOME` 未设置时默认为 `~/.config`
- 项目级 TOML 查找从 CWD 向上递归至 `.git` 边界，任何子项目都能用根目录的 `config.toml`

### Secrets（SecretResolver 管，仅 SecretStr 字段触发）

```
1. 直接环境变量    CSHORTS_<NAME>                        （host 注入首选）
2. CMD 环境变量    CSHORTS_<NAME>_CMD                     （接 1Password / pass / op）
3. OS Keychain     service="connected-shorts"             （桌面用户首选）
4. secrets.env 文件：
     a. ./secrets.env                                    （项目根，开发用）
     b. $XDG_CONFIG_HOME/connected-shorts/secrets.env     （用户级）
5. → SecretsError(code="MISSING_SECRET")
```

**注意**：Secrets **绝不**写进 `config.toml`。env_file 里的 `.env` / `secrets.env` 不被视为 secrets 专用——它们只是 dotenv 文件。pydantic-settings 会加载其中所有 `CSHORTS_*` 字段。

## Secrets：API Key 的存放（强制规范）

按以下顺序解析 API key（ASR、TikHub 等密钥同理）：

```
1. 环境变量  CSHORTS_ASR__API_KEY           （任何 host 拉起子进程时注入，首选）
2. 环境变量  CSHORTS_ASR_API_KEY_CMD       （指向一条 shell 命令，stdout 即 key）
3. macOS Keychain  service="connected-shorts", account="asr"
4. 文件      $XDG_CONFIG_HOME/connected-shorts/secrets.env   （chmod 600，gitignore）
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
  -a "asr.dashscope" \
  -w "sk-xxxxxxxx"

# 程序内取（由 infra/secrets/keychain.py 封装）
security find-generic-password -s "connected-shorts" -a "asr.dashscope" -w
```

`CSHORTS_ASR_API_KEY_CMD` 的用法举例（更通用，兼容 1Password CLI、`pass` 等）：

```bash
export CSHORTS_ASR_API_KEY_CMD='op read "op://Personal/OpenAI/api_key"'
```

## 第三方下载器路径解析

支持**两种安装方式**：

**模式 A：用户自装（推荐）**
- 在 `config.toml` 写绝对路径，或在 PATH 中能找到。
- `doctor.py` 启动时探测：`which douyin-downloader` / `which yt-dlp` / `which ffmpeg`。

**模式 B：Skill 引导安装**
- `doctor.py --install` 子命令触发。
- 安装成功后**自动写回** `config.toml`。

**路径解析逻辑**（`infra/downloaders/base.py` 实现）：

```
1. config.downloaders.<name>.bin  显式路径    → 直接用
2. config.downloaders.<name>.vendor_dir       → 用 vendored 安装
3. shutil.which("<name>")                     → PATH 兜底
4. 找不到 → DownloaderError(code="BIN_NOT_FOUND")
```

## ASR Provider 抽象

ASR 由本项目调用，**必须**走 Provider 协议，禁止散落。

内置 Provider 实现（`src/connected_shorts/infra/asr/`）：

| Provider | 用什么 | 调用形态 | 何时选 |
|---|---|---|---|
| `openai_whisper` | OpenAI `audio/transcriptions` | httpx 直连 | OpenAI 账号，质量稳 |
| `groq_whisper` | Groq `whisper-large-v3` | httpx 直连 | 速度 10x，价格更低 |
| `siliconflow_whisper` | 硅基流动等国内端点 | httpx 直连 | 国内网络优先 |
| `dashscope_qwen` | Dashscope `MultiModalConversation` | **官方 SDK** | **国内默认推荐** |
| `local_whisper`（预留） | `faster-whisper` | 本地推理 | 离线 / 隐私敏感 |

**架构分组**：
- **OpenAI 兼容组**（前三个）共享 `infra/asr/openai_compat.py` 基类。
- **Dashscope 独立实现**：API 形态完全不同，独立成 `dashscope_qwen.py`。

### Dashscope SDK 陷阱（已踩，必须知道）

1. **它不是 OpenAI 兼容**：用 `dashscope.MultiModalConversation`，不是 `openai.audio.transcriptions`。
2. **本地音频两种路径**：`file://<abs_path>` 触发 SDK 自动上传 OSS；http URL 直接用。**不要**自己实现 OSS 上传。
3. **国际版要切端点**：海外用户用 `dashscope.base_http_api_url = "https://dashscope-intl.aliyuncs.com/api/v1/"`。
4. **`asr_options.language`** 取 `"zh"` / `"en"` / `"ja"` / `"auto"`。
5. **响应解析**：`message.content` 是 list of dict，**不是字符串**，要 join `text` 字段；语种在 `message.annotations`。
6. **大文件**：dashscope 单次音频上限约 100 MB / 3 分钟，仍建议跑 `chunker.py` 切片。
7. **没有原生 async**：用 `dashscope.aigc.AioMultiModalConversation`（注意是 `Aio` 前缀）。

## 配置 Schema（pydantic-settings）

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
    cache_dir: Path | None = None

class AsrRetryConfig(BaseModel):
    max_attempts: int = 3
    backoff_seconds: int = 2

class AudioConfig(BaseModel):
    """Audio extraction parameters tuned for ASR (not music)."""
    sample_rate_hz: int = 16000   # ASR optimal; Whisper downsamples to 16k internally
    bitrate: str = "32k"          # speech-quality
    channels: int = 1             # mono
    codec: str = "libmp3lame"     # mp3 ensures broadest ASR compat (Dashscope rejects m4a/aac)
    container: Literal["mp3", "wav", "m4a"] = "mp3"

class AsrConfig(BaseModel):
    provider: Literal["openai_whisper", "groq_whisper", "siliconflow_whisper", "dashscope_qwen", "local_whisper"] = "dashscope_qwen"
    model: str = "qwen3-asr-flash"
    base_url: str | None = None
    language: str | None = None
    timeout_seconds: int = 300
    max_audio_mb: int = 25
    api_key: SecretStr | None = None
    extra_options: dict = Field(default_factory=dict)
    retry: AsrRetryConfig = AsrRetryConfig()

class VaultConfig(BaseModel):
    path: Path
    notes_subdir: str = "Shorts"
    topics_subdir: str = "Topics"
    template: str = "note.md.j2"
    overwrite_policy: Literal["overwrite", "backup", "skip", "fail"] = "backup"

class IndexConfig(BaseModel):
    path: str = ".connected-shorts/index.jsonl"
    dedup_policy: Literal["skip", "update", "append"] = "update"

class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CSHORTS_",
        env_nested_delimiter="__",
        env_file=(".env", "secrets.env"),
        extra="ignore",
    )

    vault: VaultConfig
    asr: AsrConfig = AsrConfig()
    audio: AudioConfig = AudioConfig()
    downloaders: dict[str, DownloaderConfig] = Field(default_factory=dict)
    index: IndexConfig = IndexConfig()
    work_dir: Path = Path("/tmp/connected-shorts")
    log_dir: Path = Path("~/.local/share/connected-shorts/logs")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
```

## 完整配置示例

**用户级主配置文件：`~/.config/connected-shorts/config.toml`**

```toml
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
language = "zh"
timeout_seconds = 300
max_audio_mb = 25

[audio]
# 默认值（专为 ASR 优化，不建议改）：
# sample_rate_hz = 16000   # Whisper / Dashscope 内部都会降到 16kHz
# bitrate = "32k"          # 语音质量足够
# channels = 1             # 单声道
# codec = "aac"
# container = "m4a"

[downloaders.tikhub]
cache_dir = "/home/ryan/.cache/connected-shorts/downloads"
timeout_seconds = 120

[downloaders.douyin]
bin = "/Users/ryan/.local/bin/douyin-downloader"
timeout_seconds = 120
extra_args = ["--no-watermark"]

[downloaders.ytdlp]
bin = "yt-dlp"
timeout_seconds = 180
```

**项目级开发用 `.env`（gitignore）**

```bash
CSHORTS_VAULT__PATH=/Users/ryan/Documents/ObsidianVault-Test
CSHORTS_ASR__API_KEY=sk-test-xxxxxxxx
CSHORTS_LOG_LEVEL=DEBUG
```

## doctor.py 的职责（配置自检）

```
$ uv run python scripts/doctor.py

Connected-Shorts Doctor
─────────────────────────────────────────────────
✓ Python 3.12.4
✓ Config loaded     ~/.config/connected-shorts/config.toml
✓ Vault writable    /Users/ryan/Documents/ObsidianVault
✓ Work dir          /tmp/connected-shorts
✓ ffmpeg            /opt/homebrew/bin/ffmpeg (6.1.1)
✓ yt-dlp            /Users/ryan/.local/bin/yt-dlp (2024.05.27)
✗ douyin-downloader NOT FOUND
    Try:  uv run python scripts/doctor.py --install douyin
✓ ASR provider      dashscope_qwen (model=qwen3-asr-flash)
✓ Templates         note.md.j2, note.minimal.md.j2
─────────────────────────────────────────────────
1 issue. Run with --install to attempt auto-fix.
```

**`doctor.py` 必须有的子能力**：
- `--install <name>`：触发模式 B 的引导安装
- `--print-config`：打印**脱敏后**的最终生效配置
- `--write-default`：在配置目录写出带注释的默认模板

## 测试时如何注入配置

测试**绝不**读真实用户配置目录。统一用 fixture：

```python
@pytest.fixture
def config(tmp_path) -> Config:
    return Config(
        vault=VaultConfig(path=tmp_path / "vault"),
        asr=AsrConfig(provider="dashscope_qwen", model="qwen3-asr-flash", api_key=SecretStr("sk-test")),
        downloaders={"douyin": DownloaderConfig(bin=Path("/bin/echo"))},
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

## 配置变更规范（强约束）

- 新增任意配置字段 → 同步更新：
  1. `src/connected_shorts/config.py` 的 pydantic 模型
  2. `examples/config.example.toml`
  3. 本文件（`docs/configuration.md`）
  4. `SKILL.md`（仅当影响子命令输入输出契约时）
- 配置字段**重命名**或**删除** → 必须 ADR + 在 `Config` 里保留至少一个版本的 alias + 弃用日志
- 任何字段类型变更 → 视为破坏性，必须 ADR
