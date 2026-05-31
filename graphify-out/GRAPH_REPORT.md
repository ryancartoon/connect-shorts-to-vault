# Graph Report - .  (2026-05-27)

## Corpus Check
- Corpus is ~12,853 words - fits in a single context window. You may not need a graph.

## Summary
- 521 nodes · 1266 edges · 38 communities (30 shown, 8 thin omitted)
- Extraction: 48% EXTRACTED · 52% INFERRED · 0% AMBIGUOUS · INFERRED: 662 edges (avg confidence: 0.54)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Ingestion Pipeline|Ingestion Pipeline]]
- [[_COMMUNITY_Core Pydantic Schemas & Errors|Core Pydantic Schemas & Errors]]
- [[_COMMUNITY_Note Writing & Storage|Note Writing & Storage]]
- [[_COMMUNITY_Test Fixtures & Fakes|Test Fixtures & Fakes]]
- [[_COMMUNITY_CLI Entry Points|CLI Entry Points]]
- [[_COMMUNITY_ID & URL Utilities|ID & URL Utilities]]
- [[_COMMUNITY_Provider Protocols & Adapters|Provider Protocols & Adapters]]
- [[_COMMUNITY_Wikilink & Tag Utilities|Wikilink & Tag Utilities]]
- [[_COMMUNITY_Doctor Self-Check|Doctor Self-Check]]
- [[_COMMUNITY_Audio Processing & Binary Resolution|Audio Processing & Binary Resolution]]
- [[_COMMUNITY_File Detection & Classification|File Detection & Classification]]
- [[_COMMUNITY_Domain Schema Tests|Domain Schema Tests]]
- [[_COMMUNITY_Hexagonal Architecture|Hexagonal Architecture]]
- [[_COMMUNITY_Project Identity & ADR|Project Identity & ADR]]
- [[_COMMUNITY_Configuration & Secrets|Configuration & Secrets]]
- [[_COMMUNITY_Package Smoke Tests|Package Smoke Tests]]
- [[_COMMUNITY_Reindex Utility|Reindex Utility]]
- [[_COMMUNITY_Package Init|Package Init]]
- [[_COMMUNITY_Community 31|Community 31]]
- [[_COMMUNITY_Community 32|Community 32]]
- [[_COMMUNITY_Community 33|Community 33]]
- [[_COMMUNITY_Community 34|Community 34]]
- [[_COMMUNITY_Community 35|Community 35]]
- [[_COMMUNITY_Community 36|Community 36]]
- [[_COMMUNITY_Community 37|Community 37]]

## God Nodes (most connected - your core abstractions)
1. `AudioFile` - 59 edges
2. `RawDownload` - 56 edges
3. `Transcript` - 49 edges
4. `Config` - 48 edges
5. `DownloaderError` - 44 edges
6. `AsrError` - 33 edges
7. `KnowledgeNote` - 33 edges
8. `Downloader` - 32 edges
9. `VideoMetadata` - 32 edges
10. `AsrConfig` - 30 edges

## Surprising Connections (you probably didn't know these)
- `test_transcript_with_segments()` --calls--> `TranscriptSegment`  [INFERRED]
  tests/domain/test_schemas.py → src/connected_shorts/domain/schemas.py
- `FakeDownloader` --uses--> `AudioFile`  [INFERRED]
  tests/app/test_ingest_url.py → src/connected_shorts/domain/schemas.py
- `FakeDownloader` --uses--> `RawDownload`  [INFERRED]
  tests/app/test_ingest_url.py → src/connected_shorts/domain/schemas.py
- `FakeDownloader` --uses--> `Transcript`  [INFERRED]
  tests/app/test_ingest_url.py → src/connected_shorts/domain/schemas.py
- `FakeDownloader` --uses--> `VideoMetadata`  [INFERRED]
  tests/app/test_ingest_url.py → src/connected_shorts/domain/schemas.py

## Hyperedges (group relationships)
- **Layered Architecture Participation** — agent_skill-interface-layer, agent_app-layer, agent_domain-layer, agent_infra-layer [EXTRACTED 1.00]
- **End-to-End Ingestion Pipeline** — skill_cshorts-ingest, skill_cshorts-write-note, agent_asrprovider-protocol, agent_downloader-protocol, agent_ffmpeg, agent_obsidian-writer, agent_jsonl-index [EXTRACTED 1.00]
- **ASR Provider Implementations** — agent_openai-whisper, agent_groq-whisper, agent_siliconflow-whisper, agent_dashscope-qwen, agent_asrprovider-protocol [EXTRACTED 1.00]

## Communities (38 total, 8 thin omitted)

### Community 0 - "Ingestion Pipeline"
Cohesion: 0.06
Nodes (73): _get_asr_provider(), ingest_url(), Use case: ingest a short-video URL.  Layer: app  |  Exports: ingest_url. Orchest, Factory: create an AsrProvider from config., Ingest a URL: download, extract audio, optionally transcribe.      Args:, BaseAsrProvider, Base ASR provider with retry and logging.  Layer: infra  |  Exports: BaseAsrProv, Wraps provider-specific transcribe() with retry and structured logging. (+65 more)

### Community 1 - "Core Pydantic Schemas & Errors"
Cohesion: 0.07
Nodes (67): DownloaderConfig, DownloaderError, Video download failure (subprocess, network, parse)., Downloader, Core Pydantic schemas.  Layer: domain  |  Exports: VideoMetadata, RawDownload, A, 下载器统一输出 -- 所有平台必须能填出这个模型.      缺失字段一律 None, 禁止用空串占位., RawDownload, VideoMetadata (+59 more)

### Community 2 - "Note Writing & Storage"
Cohesion: 0.06
Nodes (43): Use case: write a structured knowledge note to the vault.  Layer: app  |  Export, Write a KnowledgeNote into the Obsidian vault.      Returns:         dict with k, write_note(), Vault write / index update failure., StorageError, Index, KnowledgeWriter, 返回写入的 .md 路径. 实现负责: 模板渲染, 去重, 双链刷新, 原子写. (+35 more)

### Community 3 - "Test Fixtures & Fakes"
Cohesion: 0.10
Nodes (38): FakeAsr, FakeAudioExtractor, FakeDownloader, _make_config(), Tests: app/ingest_url use case with fakes.  Layer: app (unit test using fake inf, Test that --no-asr skips ASR., Fake downloader for testing., Fake audio extractor that creates a dummy audio file. (+30 more)

### Community 4 - "CLI Entry Points"
Cohesion: 0.07
Nodes (31): main(), CLI entry: ingest a short-video URL.  Contract: see Agent.md §4.2 — stdout = sin, Ingest a URL and emit structured JSON to stdout., main(), CLI entry: write a knowledge note into the Obsidian vault.  Contract: see Agent., Read a KnowledgeNote JSON and write it to the vault., AudioError, ConnectedShortsError (+23 more)

### Community 5 - "ID & URL Utilities"
Cohesion: 0.11
Nodes (15): _is_allowed_char(), normalize_url(), Stable ID, slug generation, and URL normalization.  Layer: domain  |  Exports: s, 把视频标题转为文件名安全的 slug.      Args:         title: 原始标题, 可包含中文, emoji, 空格.         ma, 去掉跟踪参数, 返回规范化 URL.      Examples:         >>> normalize_url("https://v.douyin.co, 为 URL 生成短哈希(用于 JSONL 索引去重).      Returns:         16 字符的 hex SHA-256 前缀, 足够避免碰撞., slugify(), url_hash() (+7 more)

### Community 6 - "Provider Protocols & Adapters"
Cohesion: 0.11
Nodes (27): ASR Provider Abstraction, ASR Audio Chunker, AsrProvider Protocol, AudioExtractor Protocol, Dashscope qwen3-asr-flash, Downloader Protocol, ffmpeg Audio Extractor, Groq Whisper ASR (+19 more)

### Community 7 - "Wikilink & Tag Utilities"
Cohesion: 0.12
Nodes (12): extract_wikilinks(), infer_topic_links(), normalize_tag(), Wikilink and tag normalization utilities.  Layer: domain  |  Exports: normalize_, 统一 tag 格式: 去掉首尾空白, 转小写, 空格改连字符.      Examples:         >>> normalize_tag("  AI S, 从文本中提取 Obsidian 双链 [[...]] 的目标.      Examples:         >>> extract_wikilinks("Se, 把 topics 列表转为规范化双链目标名.      每个 topic 会被 slugified 为适合文件名 / 链接名的格式,     但保留中文(区别于, Tests: domain link utilities.  Layer: domain (unit test). (+4 more)

### Community 8 - "Doctor Self-Check"
Cohesion: 0.20
Nodes (18): _check_asr(), _check_bin(), _check_config(), _check_pkg(), _check_python(), _check_vault(), CheckResult, main() (+10 more)

### Community 9 - "Audio Processing & Binary Resolution"
Cohesion: 0.17
Nodes (13): chunk_audio_if_needed(), _file_size_mb(), Audio chunking for large files before ASR upload.  Layer: infra  |  Exports: chu, Split audio into chunks if it exceeds max_audio_mb.      Returns:         List o, bin(), Downloader base utilities: binary resolution and common subprocess helpers.  Lay, Resolve a downloader binary using config -> vendor_dir -> PATH.      Args:, resolve_bin() (+5 more)

### Community 10 - "File Detection & Classification"
Cohesion: 0.14
Nodes (13): files, code, document, image, paper, video, graphifyignore_patterns, needs_graph (+5 more)

### Community 11 - "Domain Schema Tests"
Cohesion: 0.22
Nodes (4): Tests: domain schemas.  Layer: domain (unit test)., VideoMetadata can be created with minimum required fields., test_transcript_with_segments(), test_video_metadata_minimal()

### Community 12 - "Hexagonal Architecture"
Cohesion: 0.48
Nodes (7): Application Layer (Use Cases), Domain Layer (Core Models), Domain Zero External Dependency, Hexagonal Clean Architecture, Infrastructure Layer (Adapters), No Pipeline Abstraction Decision, Skill Interface Layer

### Community 13 - "Project Identity & ADR"
Cohesion: 0.33
Nodes (6): Architecture Decision Record, connected-shorts, OpenClaw Skill Form Factor, Two-Subcommand Split, uv Package Manager, README Overview

### Community 14 - "Configuration & Secrets"
Cohesion: 0.40
Nodes (5): Configuration System, Three Configuration Categories, doctor.py Self-Check, pydantic-settings, Secrets Management

### Community 15 - "Package Smoke Tests"
Cohesion: 0.40
Nodes (3): Smoke tests: package imports and version sanity.  If this file fails, the projec, Every entry point in pyproject.toml must be importable., test_cli_modules_importable()

### Community 16 - "Reindex Utility"
Cohesion: 0.50
Nodes (3): main(), CLI entry: rebuild the JSONL index by scanning the vault.  Stub for Phase 2., Not yet implemented — see Agent.md §8 Phase 2.

## Knowledge Gaps
- **41 isolated node(s):** `code`, `document`, `paper`, `image`, `video` (+36 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **8 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Config` connect `Test Fixtures & Fakes` to `Doctor Self-Check`, `Core Pydantic Schemas & Errors`, `Note Writing & Storage`, `Ingestion Pipeline`?**
  _High betweenness centrality (0.129) - this node is a cross-community bridge._
- **Why does `RawDownload` connect `Core Pydantic Schemas & Errors` to `Ingestion Pipeline`, `Note Writing & Storage`, `Test Fixtures & Fakes`?**
  _High betweenness centrality (0.081) - this node is a cross-community bridge._
- **Why does `DownloaderError` connect `Core Pydantic Schemas & Errors` to `Audio Processing & Binary Resolution`, `Test Fixtures & Fakes`, `CLI Entry Points`?**
  _High betweenness centrality (0.064) - this node is a cross-community bridge._
- **Are the 57 inferred relationships involving `AudioFile` (e.g. with `FakeDownloader` and `str`) actually correct?**
  _`AudioFile` has 57 INFERRED edges - model-reasoned connections that need verification._
- **Are the 54 inferred relationships involving `RawDownload` (e.g. with `DownloaderContract` and `str`) actually correct?**
  _`RawDownload` has 54 INFERRED edges - model-reasoned connections that need verification._
- **Are the 47 inferred relationships involving `Transcript` (e.g. with `FakeDownloader` and `str`) actually correct?**
  _`Transcript` has 47 INFERRED edges - model-reasoned connections that need verification._
- **Are the 45 inferred relationships involving `Config` (e.g. with `Path` and `FakeDownloader`) actually correct?**
  _`Config` has 45 INFERRED edges - model-reasoned connections that need verification._