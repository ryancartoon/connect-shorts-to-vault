# Agent Collaboration — connected-shorts

> 本节专门写给所有未来要在这个仓库里改代码的 AI Agent。
> 模块边界、文档规范、Prompt 规范、Task 拆分、Code Gen 策略、ADR。

## 模块边界（**最重要的一条**）

| 你要做的事 | 你只能改 | 你绝不能动 |
|---|---|---|
| 加一个新平台下载器 | `infra/downloaders/<new>.py` + `_registry.py` | `domain/`、`app/`、其他平台 |
| 改 Markdown 模板 | `templates/*.j2` | `domain/templates.py` 的渲染逻辑（除非加新变量） |
| 修复 ffmpeg 抽音频 bug | `infra/audio/ffmpeg.py` | `domain/schemas.py:AudioFile`（如要改字段先发 ADR） |
| 改 Skill 子命令的参数 | `cli/*.py` + `SKILL.md` + ADR | `app/` use case 的签名 |
| 引入新依赖 | `pyproject.toml` + 本文件选型表 + PR 说明 | — |

**违反边界 = PR 被拒**，无论代码多漂亮。

## 文档规范

每个**公共**函数/类必须有 docstring，格式：

```python
def slugify(title: str, *, max_length: int = 60) -> str:
    """把视频标题转为文件名安全的 slug。

    Args:
        title: 原始标题，可包含中文、emoji、空格。
        max_length: 截断长度，按字符算（非字节）。

    Returns:
        小写、连字符分隔、纯 ASCII+中文的 slug。

    Examples:
        >>> slugify("Transformer 原理 #1")
        'transformer-原理-1'
    """
```

每个模块顶部必须有一行注释说明**这个模块属于哪一层、对外暴露什么**：

```python
# Layer: domain  | Exports: VideoMetadata, KnowledgeNote, AudioFile
# Pure logic; no I/O, no third-party calls beyond pydantic.
```

## Prompt 规范（与 host Agent 通信）

虽然本项目自己**不**调 LLM，但 `SKILL.md` 是给 host Agent 看的 prompt。SKILL.md 必须：

1. **第一段 30 字内**说清能力（host Agent 用它做工具选择）。
2. **明确列出**每个子命令的 input/output JSON schema（host Agent 据此构造调用参数）。
3. **明确写出**典型工作流，告诉 host Agent "先调 A，做 ASR+LLM，再调 B"。
4. 避免内部实现细节（host Agent 不需要知道用了 ffmpeg）。

## Task 拆分准则（给 Agent 派活时）

把一个需求按以下顺序问自己：
1. 这个改动是否跨越多层？ → **拆**。一个 PR 只动一层。
2. 是否新增/修改对外契约？ → **先写 ADR + 改 SKILL.md，再写代码**。
3. 是否能从 `domain/` 单测驱动？ → **能就先写测试**。
4. infra 改动 → 必须有契约测试。

## Code Generation 策略

派给 AI 的提示，必须显式包含：
- 本文件（Agent.md）的链接。
- 涉及到的层（domain / app / infra / cli）。
- 涉及到的协议（如 `Downloader`）。
- 是否需要更新 `SKILL.md` 与 `templates/`。

**坏例子**：「帮我加 B 站下载支持」
**好例子**：「在 `infra/downloaders/bilibili.py` 新建 `BilibiliDownloader`，实现 `domain.protocols.Downloader`，URL 形如 `bilibili.com/video/BV...` 与 `b23.tv/...`；包装现有的 `infra/process/runner.py` 调用第三方 CLI；在 `_registry.py` 注册；运行契约测试验证；不要改 domain。」

## ADR（Architecture Decision Record）

任何**架构级**决策必须在 `docs/adr/` 留档。

### ADR 模板

```markdown
## Status
Accepted | Superseded by ADR-XXXX

## Context
<为什么需要决策>

## Decision
<选了什么>

## Consequences
<利弊、迁移成本>

## Alternatives Considered
<候选方案 + 拒绝原因>
```

### 触发 ADR 的事件

- 改任何 `cli/*.py` 的 stdout JSON 字段
- 改 `domain/schemas.py` 任何字段
- 引入任何选型表里没有的依赖
- 替换某个核心适配器
- 配置字段重命名或删除
