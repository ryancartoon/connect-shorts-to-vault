"""Custom exception hierarchy for connected-shorts.

Layer: shared  |  Exports: ConnectedShortsError and subclasses.
All exceptions carry a machine-readable code, human message, and optional context dict.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ErrorInfo:
    """Structured error payload for JSON stdout."""

    code: str
    message: str
    context: dict[str, Any] = field(default_factory=dict)


class ConnectedShortsError(Exception):
    """Root exception."""

    def __init__(self, code: str, message: str, context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.info = ErrorInfo(code=code, message=message, context=context or {})

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.info.code,
            "message": self.info.message,
            "context": self.info.context,
        }


class ConfigError(ConnectedShortsError):
    """Missing or invalid configuration."""


class DownloaderError(ConnectedShortsError):
    """Video download failure (subprocess, network, parse)."""


class AudioError(ConnectedShortsError):
    """ffmpeg extraction failure."""


class AsrError(ConnectedShortsError):
    """ASR transcription failure."""


class StorageError(ConnectedShortsError):
    """Vault write / index update failure."""


class SecretsError(ConnectedShortsError):
    """API key / secret resolution failure."""
