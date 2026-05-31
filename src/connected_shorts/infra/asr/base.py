"""Base ASR provider with retry and logging.

Layer: infra  |  Exports: BaseAsrProvider.
Not a Protocol — concrete base class for shared infra logic.
"""

from __future__ import annotations

from typing import Any

import structlog

from connected_shorts.config import AsrConfig
from connected_shorts.domain.protocols import AsrProvider
from connected_shorts.domain.schemas import AudioFile, Transcript
from connected_shorts.errors import AsrError
from connected_shorts.infra.process.retry import BackoffConfig, with_backoff

log = structlog.get_logger(__name__)


class BaseAsrProvider(AsrProvider):
    """Wraps provider-specific transcribe() with retry and structured logging."""

    def __init__(self, cfg: AsrConfig) -> None:
        self._cfg = cfg

    async def transcribe(
        self,
        audio: AudioFile,
        *,
        language: str | None = None,
        prompt: str | None = None,
    ) -> Transcript:
        log.info(
            "asr.transcribe.start",
            provider=self.name,
            audio_path=str(audio.path),
            duration=audio.duration_seconds,
        )

        async def _call() -> Transcript:
            return await self._do_transcribe(audio, language=language, prompt=prompt)

        try:
            result = await with_backoff(
                _call,
                should_retry=lambda exc: (
                    isinstance(exc, AsrError)
                    and exc.info.code in {"RATE_LIMIT", "TIMEOUT", "SERVER_ERROR"}
                ),
                config=BackoffConfig(
                    max_attempts=self._cfg.retry.max_attempts,
                    base_seconds=self._cfg.retry.backoff_seconds,
                ),
            )
        except AsrError:
            raise
        except Exception as exc:
            raise AsrError(
                code="ASR_UNEXPECTED",
                message=f"Unexpected error during ASR: {exc}",
                context={"provider": self.name, "audio": str(audio.path)},
            ) from exc

        log.info(
            "asr.transcribe.done",
            provider=self.name,
            audio_path=str(audio.path),
            language=result.language,
            text_len=len(result.text),
        )
        return result

    async def _do_transcribe(
        self,
        audio: AudioFile,
        *,
        language: str | None = None,
        prompt: str | None = None,
    ) -> Transcript:
        """Subclasses override this."""
        raise NotImplementedError

    def _mask_key(self, key: str) -> str:
        if len(key) > 8:  # noqa: PLR2004
            return key[:3] + "***" + key[-4:]
        return "***"

    def _headers(self) -> dict[str, str]:
        return {}

    def _request_kwargs(self) -> dict[str, Any]:
        return {}
