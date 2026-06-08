"""Unified configuration using pydantic-settings.

Layer: shared  |  Exports: Config, load_config.
Handles TOML file, env vars, .env file, and nested models.
Secrets are loaded transparently via pydantic-settings from secrets.env
located next to the active config.toml (profile-aware).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    DotEnvSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)


class DownloaderRetryConfig(BaseModel):
    max_attempts: int = 3
    backoff_seconds: int = 2


class DownloaderConfig(BaseModel):
    bin: Path | None = None
    vendor_dir: Path | None = None
    timeout_seconds: int = 120
    extra_args: list[str] = Field(default_factory=list)
    cache_dir: Path | None = None
    retry: DownloaderRetryConfig = DownloaderRetryConfig()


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


class TikHubConfig(BaseModel):
    """TikHub API configuration.

    Set via env var: CSHORTS_TIKHUB__API_KEY
    (or add to profile secrets.env).
    """

    api_key: SecretStr | None = None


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
    tikhub: TikHubConfig = TikHubConfig()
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
        cfg_dir = _resolve_config_dir()
        sources: list[PydanticBaseSettingsSource] = [
            init_settings,
            env_settings,
            dotenv_settings,
        ]

        # Profile-aware secrets.env: lives next to config.toml.
        # Placed before TOML so explicit env vars still win.
        if cfg_dir is not None:
            secrets_path = cfg_dir / "secrets.env"
            if secrets_path.exists():
                sources.append(
                    DotEnvSettingsSource(
                        settings_cls,
                        env_file=secrets_path,
                        env_file_encoding="utf-8",
                    )
                )

        toml_path = _resolve_toml_path(cfg_dir)
        if toml_path is not None:
            sources.append(TomlConfigSettingsSource(settings_cls, toml_file=toml_path))

        sources.append(file_secret_settings)
        return tuple(sources)


def _resolve_config_dir() -> Path | None:
    """按优先级查找配置目录.

    目录语义: CSHORTS_CONFIG_PATH 现在指向目录而非文件。
    目录内约定包含 config.toml 和 secrets.env。
    """
    # 1. env override (最高)
    env_path = os.environ.get("CSHORTS_CONFIG_PATH")
    if env_path:
        p = Path(env_path)
        if p.is_dir():
            return p

    # 2. project-level: walk up from CWD to .git boundary
    cwd = Path.cwd()
    for dir_ in [cwd, *cwd.parents]:
        for name in ("config.toml", ".connected-shorts.toml"):
            if (dir_ / name).exists():
                return dir_
        if (dir_ / ".git").exists():
            break

    # 3. user-level (XDG)
    xdg_home = os.environ.get("XDG_CONFIG_HOME")
    if xdg_home:
        xdg_dir = Path(xdg_home) / "connected-shorts"
    else:
        xdg_dir = Path.home() / ".config" / "connected-shorts"
    if (xdg_dir / "config.toml").exists():
        return xdg_dir

    return None


def _resolve_toml_path(cfg_dir: Path | None = None) -> Path | None:
    """从配置目录派生 TOML 文件路径."""
    d = cfg_dir or _resolve_config_dir()
    if d is None:
        return None
    for name in ("config.toml", ".connected-shorts.toml"):
        p = d / name
        if p.exists():
            return p
    return None


def load_config(**overrides: Any) -> Config:
    """Load configuration from all sources with optional overrides."""
    return Config(**overrides)
