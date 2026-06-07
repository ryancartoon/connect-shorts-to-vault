# Conventions — connected-shorts

> 开发规范：Typing、Lint/Format、测试、日志、错误处理、Git、LLM 行为准则。

## Typing

- **`from __future__ import annotations`** 全局打开。
- 公共 API（`domain/`、`app/`、`cli/`）**必须**有完整 type hints。
- 用 PEP 695 语法：`def f[T](x: T) -> T: ...`。
- 严禁 `Any`，除非紧贴外部 JSON 边界，且加 `# noqa: ANN401` 注释说明。
- `mypy --strict` 在 `src/connected_shorts/domain` 和 `src/connected_shorts/app` 必须通过；`infra/` 允许 `--no-strict-optional`。

## Lint / Format

配置在 `ruff.toml`：

```toml
target-version = "py312"
line-length = 100

[lint]
select = ["E","F","W","I","N","UP","B","SIM","ASYNC","ANN","RUF","S","PL","TID","PT"]
ignore = ["ANN401", "PLR0913"]

[lint.per-file-ignores]
"tests/**" = ["S101", "ANN", "PLR2004"]
"scripts/**" = ["T201"]   # 允许 print（JSON 输出走 stdout）

[format]
quote-style = "double"
```

提交前必跑：

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest tests/ -q
```

## 测试

- **单测**：`tests/domain/`、`tests/app/`，禁用网络/文件系统（mock + fake）。
- **集成测试**：`tests/infra/`，加 `@pytest.mark.integration`，CI 默认跳过，本地 `uv run pytest -m integration` 跑。
- **契约测试**：每个 `Downloader` 实现必须跑相同契约测试套件。
- 覆盖率目标：`domain/` 95%+，`app/` 85%+，`infra/` 不要求。

## 日志

```python
import structlog
log = structlog.get_logger(__name__)
log.info("download.start", url=url, platform=platform, attempt=1)
```

- 所有日志走 `structlog`，输出 JSON，写 stderr（stdout 留给 host Agent 的协议输出）。
- 事件名用 `dot.case`，键值用 `snake_case`。
- 禁止把整个 transcript / 大字段当日志值。
- 每条日志自动带 `session_id` 字段（6 字符 hex），便于按调用 grep 定位。
- 默认输出到 stderr + `~/.local/share/connected-shorts/logs/connected-shorts.log`（rotating，10MB × 5）。
- 敏感字段（`*_key` / `*_token`）由 processor 自动遮罩。

## 错误处理

- 自定义异常根：`connected_shorts.errors.ConnectedShortsError`。
- 分类：`DownloaderError`、`AudioError`、`StorageError`、`ConfigError`、`AsrError`。
- 每个错误带 `code: str`（机器可读）、`message: str`、`context: dict`。
- 入口脚本 catch 根异常 → 转为 JSON 错误 → 非零退出码。

## Git

- 分支：`main`（保护）+ feature 分支。
- Commit：Conventional Commits（`feat:`/`fix:`/`refactor:`/`docs:`/`test:`/`chore:`）。
- 每个 PR ≤ 400 行 diff（超出请拆）。
- 任何破坏 `cshorts <subcommand>` 输入输出契约的改动 → 必须新增 ADR。

## LLM 编码行为准则

> 帮助 AI Agent 减少常见编码失误。对 trivial 任务可酌情放宽。

### Think Before Coding（先想再写）

**不要假设。不要隐藏困惑。把 tradeoff 摆到台面上。**

实现之前：
- 显式说出你的假设。不确定就问。
- 如果存在多种解读——说出来，不要默默选一个。
- 如果有更简单的做法——指出来。该反对就反对。
- 如果某件事不清楚——停下来，说清哪里不清楚，然后问。

### Simplicity First（简单优先）

**写能解决问题的最少代码。不加任何推测性的东西。**

- 不做需求之外的功能。
- 不为一次性代码造抽象。
- 不为没人要求的"灵活性"或"可配置性"加代码。
- 不为不可能发生的场景写错误处理。
- 如果你写了 200 行而它本可以 50 行——重写。

问自己："资深工程师会觉得这过度复杂吗？"如果是，简化。

### Surgical Changes（手术式修改）

**只改你必须改的。只清理你自己造成的混乱。**

改已有代码时：
- 不要"顺便改进"相邻的代码、注释或格式。
- 不要重构没坏的东西。
- 匹配已有风格，即使你习惯不同。
- 如果发现无关的死代码——提一句，别删掉。

当你的改动产生 orphan：
- 删掉**你的改动**导致不再使用的 import/变量/函数。
- 不要删本来就存在的死代码（除非被要求）。

评判标准：每一行改动的代码都应该能直接追溯到用户的需求。

### Goal-Driven Execution（目标驱动执行）

**定义成功标准。循环直到验证通过。**

把任务转化为可验证的目标：
- "加验证" → "先写非法输入的测试，然后让它们通过"
- "修 bug" → "先写能复现它的测试，然后让它通过"
- "重构 X" → "确保重构前后测试都通过"

对于多步骤任务，给出简短计划：
```
1. [步骤] → 验证：[检查点]
2. [步骤] → 验证：[检查点]
3. [步骤] → 验证：[检查点]
```

强成功标准让你可以独立循环。弱标准（"让它能跑"）需要不断澄清。

**这些准则生效的标志**：diff 中不必要的改动变少、因过度复杂导致的返工变少、clarifying question 在实现之前而非错误之后。
