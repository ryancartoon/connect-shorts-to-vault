"""Unified configuration using pydantic-settings.

Layer: shared  |  Exports: Config, load_config.
Handles TOML file, env vars, .env file, and nested models.
Secrets (API keys) are *not* resolved here; use infra/secrets/resolver.py.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)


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
    """Audio extraction parameters tuned for ASR (not music playback).

    Defaults: 16 kHz mono MP3 @ 32 kbps — what Whisper / Dashscope actually
    consume internally. Yields ~5-10x smaller files than CD-quality output,
    with no measurable impact on transcription accuracy.

    Note: MP3 chosen over M4A/AAC because Dashscope qwen3-asr-flash rejects
    AAC-in-MP4 containers (HTTP 400 "audio format is illegal"). MP3 is
    universally supported across all ASR providers.
    """

    sample_rate_hz: int = 16000
    bitrate: str = "32k"
    channels: int = 1
    codec: str = "libmp3lame"
    container: Literal["mp3", "wav", "m4a"] = "mp3"


class AsrConfig(BaseModel):
    provider: Literal[
        "openai_whisper",
        "groq_whisper",
        "siliconflow_whisper",
        "dashscope_qwen",
        "local_whisper",
    ] = "dashscope_qwen"
    model: str = "qwen3-asr-flash"
    base_url: str | None = None
    language: str | None = None
    timeout_seconds: int = 300
    max_audio_mb: int = 25
    api_key: SecretStr | None = None
    extra_options: dict[str, Any] = Field(default_factory=dict)
    retry: AsrRetryConfig = AsrRetryConfig()


class OutputConfig(BaseModel):
    """Output directory: where Markdown notes and the index live.

    No longer Obsidian-specific. Notes are organized as:
        <dir>/<notes_subdir>/{platform}_{author}/{YYYY-MM}.md
    """

    dir: Path
    notes_subdir: str = "Notes"
    section_template: str = "section.md.j2"
    month_template: str = "month.md.j2"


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

    output: OutputConfig
    asr: AsrConfig = AsrConfig()
    audio: AudioConfig = AudioConfig()
    downloaders: dict[str, DownloaderConfig] = Field(default_factory=dict)
    index: IndexConfig = IndexConfig()
    work_dir: Path = Path("/tmp/connected-shorts")  # noqa: S108
    log_dir: Path = Path("~/.local/share/connected-shorts/logs")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        toml_path = _resolve_toml_path()
        sources: list[PydanticBaseSettingsSource] = [
            init_settings,
            env_settings,
            dotenv_settings,
        ]
        if toml_path is not None:
            sources.append(TomlConfigSettingsSource(settings_cls, toml_file=toml_path))
        sources.append(file_secret_settings)
        return tuple(sources)


def _resolve_toml_path() -> Path | None:
    """按优先级查找 TOML 配置文件.

    Host-agnostic resolution: XDG standard + project-root + env override.
    """
    # 1. env override (最高)
    env_path = os.environ.get("CSHORTS_CONFIG_PATH")
    if env_path:
        p = Path(env_path)
        if p.exists():
            return p

    # 2. project-level: walk up from CWD to .git boundary
    cwd = Path.cwd()
    for dir_ in [cwd, *cwd.parents]:
        for name in ("config.toml", ".connected-shorts.toml"):
            p = dir_ / name
            if p.exists():
                return p
        if (dir_ / ".git").exists():
            break

    # 3. user-level (XDG)
    xdg_home = os.environ.get("XDG_CONFIG_HOME")
    if xdg_home:
        p = Path(xdg_home) / "connected-shorts" / "config.toml"
    else:
        p = Path.home() / ".config" / "connected-shorts" / "config.toml"
    if p.exists():
        return p

    return None


def load_config(**overrides: Any) -> Config:
    """Load configuration from all sources with optional overrides."""
    cfg = Config(**overrides)

    # Resolve secrets for fields still empty after pydantic-settings
    if cfg.asr.api_key is None:
        from connected_shorts.infra.secrets.resolver import resolve_secret
        from connected_shorts.errors import SecretsError

        try:
            key = resolve_secret("CSHORTS_ASR__API_KEY")
            cfg.asr.api_key = SecretStr(key)
        except SecretsError:
            pass  # Let downstream validation handle missing keys

    return cfg
