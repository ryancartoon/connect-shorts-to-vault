# Risks — connected-shorts

| 风险 | 影响 | 缓解 / 替代 |
|---|---|---|
| TikHub API 不可用 | 所有平台入库失败 | 设计上下载器已可插拔；fallback 到 douyin-downloader / yt-dlp；监控 `doctor.py` 报警 |
| ASR API key 泄漏（日志 / stdout JSON） | 资金损失 + 隐私 | `SecretStr` + `structlog` 脱敏处理器 + stdout JSON schema 单测断言不含 `*key*`/`*token*` |
| ASR 服务限流 / 中断 | 入库失败 | 重试 2 次 + 指数退避；失败不阻塞流程，`transcript=null` 退化为仅元数据笔记 |
| ASR 长音频超额（>25MB） | 单条请求失败 | `infra/audio/chunker.py` 按静音段切片 + 并发上传 + 文本顺序拼回 |
| 用户切换 ASR Provider | 旧笔记仍能复读 | `Transcript.provider` 字段持久化到 frontmatter，审计可查 |
| Dashscope OSS 上传依赖网络 | 本地大文件转写慢 | `file://` 上传 ≤ 100 MB；超过则强制切片 |
| Dashscope SDK 升级破坏 message 结构 | 解析失败 | 锁定 `dashscope>=1.20,<2.0`；契约测试用 fixture 回放 |
| 短视频平台风控（小红书、视频号尤甚） | 间歇性下载失败 | TikHub API 处理；标注"best effort"层级 |
| Obsidian Vault 被用户同时手改 | 写冲突 / `.bak` 堆积 | 原子写（临时文件 + `os.replace`）；冲突时 `.bak.<timestamp>` |
| JSONL 索引随时间膨胀 | 加载慢 | Phase 1 量级（< 10k 条）无影响；超过则切 sqlite |
| 子进程下载产物结构跨版本变化 | 解析失败 | 适配器内做 schema 探测 + 版本号记录在 `RawDownload.downloader` |
| host Agent 调用契约变化 | Skill 被废 | SKILL.md 锁版本号；契约变更走 ADR；保留旧子命令至少 1 个大版本 |
| `Protocol` + `runtime_checkable` 性能 | 高频调用慢 | 路由只在入口一次性匹配，非热路径，无影响 |
| 用户多设备（Mac + iPad） | Vault 同步冲突 | 推荐用户启用 Obsidian Sync 或 iCloud；本项目不解决多端写问题 |
