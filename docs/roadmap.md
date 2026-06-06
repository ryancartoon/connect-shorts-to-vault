# Roadmap — connected-shorts

> 关键原则：**每个 Phase 都不应破坏前一个 Phase 的契约**。Phase 5 仍然能调 Phase 1 的 `ingest.py`。

## Phase 1 — MVP 闭环 ✅

**目标**：短视频链接 → Obsidian 中出现一篇结构化笔记。

- [x] 项目骨架（uv / pyproject / ruff / mypy / pytest）
- [x] `domain/` 完整：schemas、protocols、templates、ids、links
- [x] `infra/downloaders/tikhub.py`（TikHub-API-Python-SDK，多平台覆盖）
- [x] `infra/downloaders/douyin.py`（jiji262 备选）
- [x] `infra/downloaders/ytdlp.py`（通用兜底）
- [x] `infra/downloaders/router.py`（URL → 适配器路由）
- [x] `infra/audio/ffmpeg.py`
- [x] `infra/asr/`：多 Provider（openai / groq / siliconflow / dashscope）
- [x] `infra/storage/obsidian.py`（frontmatter + 双链 + 原子写）
- [x] `infra/storage/index_jsonl.py`（URL 哈希去重）
- [x] `cli/ingest.py` + `cli/write_note.py` + `cli/doctor.py`
- [x] `SKILL.md` 通过 host Agent 实际调用走通一次
- [x] 缓存：同 URL 下载去重（`{platform}_{video_id}` 缓存目录 + alias 映射）
- [x] 单文件日志 + `session_id` 注入

## Phase 2 — 平台广度 + 体验打磨

- 补全 TikTok / 小红书 / 视频号 / Instagram / Twitter / YouTube / Kuaishou / Weibo 支持（TikHub API 已覆盖，主要做验证和 fallback）
- 增量更新：同 URL 二次入库时检测内容变化，写入差异附录
- 双链智能化：从 `topics` 推断的 `[[…]]` 自动创建 stub 笔记到 `vault/Topics/`
- 模板系统：暴露 `templates/` 给用户自定义；提供 `note.minimal.md.j2`、`note.academic.md.j2`
- `cli/reindex.py`：扫描 vault，重建 jsonl 索引，修复孤儿链接

## Phase 3 — 检索接口（按需）

> 仅当用户在 host Agent 里说"找我之前看的关于 X 的视频"，且 host Agent 自身搜索不够时启动。

- 新增 `cli/search.py`：BM25（`rank-bm25` 单文件库，零服务）
- 输出 JSON 列表给 host Agent，host Agent 自己做 rerank / 答题
- **本项目不实现 LLM 调用**，仍由 host Agent 把搜出的笔记内容喂给它自己

## Phase 4 — 向量化 / RAG（如果 Phase 3 不够）

- 加 `domain/protocols.py:Embedder` 协议
- 实现两个适配器：`infra/embed/host_agent.py` + `infra/embed/local.py`
- 向量库选 **chromadb**（embed 文件即数据库，零运维）
- 新增 `cli/build_vectors.py` + `cli/search_vectors.py`
- ⚠️ 嵌入模型升级会让旧向量失效，把模型名写入向量条目元数据

## Phase 5 — Personal AI Learning System（远期）

- 知识图谱可视化：扫双链生成 GraphML / d3 网页
- 学习分析：基于笔记的时间序列分析
- 主动复习：根据遗忘曲线给 host Agent 输出"该复习的笔记"
- 多模态：保留截帧 / OCR / 字幕原始时间轴

## 演进时**绝不**做的事

- ❌ 不要把 host Agent 的 LLM/ASR 能力"内化"到本项目（违反职责边界）
- ❌ 不要为了"通用性"把本项目改成 Web 服务（破坏 Skill 形态）
- ❌ 不要在 domain 层加任何 I/O
- ❌ 不要因为某个适配器失效而下线核心 use case（应通过路由 fallback 解决）
