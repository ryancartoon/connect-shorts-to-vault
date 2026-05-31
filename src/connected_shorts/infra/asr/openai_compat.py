"""OpenAI-compatible ASR base class (shared by openai / groq / siliconflow).

Layer: infra  |  Exports: OpenAiCompatAsrProvider.
Subclasses only need to set base_url and default model.
"""

from __future__ import annotations

import httpx

from connected_shorts.config import AsrConfig
from connected_shorts.domain.schemas import AudioFile, Transcript, TranscriptSegment
from connected_shorts.errors import AsrError
from connected_shorts.infra.asr.base import BaseAsrProvider


class OpenAiCompatAsrProvider(BaseAsrProvider):
    """ASR via OpenAI-compatible /audio/transcriptions endpoint."""

    _default_base_url: str = ""
    _default_model: str = "whisper-1"

    def __init__(self, cfg: AsrConfig) -> None:
        super().__init__(cfg)
        self._base_url = (cfg.base_url or self._default_base_url).rstrip("/")
        self._model = cfg.model or self._default_model
        if not cfg.api_key:
            raise AsrError(
                code="MISSING_API_KEY",
                message=f"API key required for provider {self.name}",
                context={"provider": self.name},
            )
        self._api_key = cfg.api_key.get_secret_value()

    async def _do_transcribe(
        self,
        audio: AudioFile,
        *,
        language: str | None = None,
        prompt: str | None = None,
    ) -> Transcript:
        url = f"{self._base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self._api_key}"}

        data: dict[str, str] = {"model": self._model}
        if language:
            data["language"] = language
        if prompt:
            data["prompt"] = prompt

        files = {"file": (audio.path.name, audio.path.read_bytes(), "audio/mpeg")}

        async with httpx.AsyncClient(timeout=self._cfg.timeout_seconds) as client:
            resp = await client.post(url, headers=headers, data=data, files=files)

        if resp.status_code != 200:  # noqa: PLR2004
            raise AsrError(
                code="ASR_HTTP",
                message=f"ASR HTTP {resp.status_code}: {resp.text[:500]}",
                context={
                    "provider": self.name,
                    "status_code": resp.status_code,
                    "response": resp.text[:2000],
                },
            )

        payload = resp.json()
        text = payload.get("text", "")
        segments = [
            TranscriptSegment(
                start_seconds=s.get("start", 0.0),
                end_seconds=s.get("end", 0.0),
                text=s.get("text", ""),
            )
            for s in payload.get("segments", [])
        ]
        return Transcript(
            text=text,
            language=language,
            segments=segments,
            provider=f"{self.name}:{self._model}",
            duration_seconds=audio.duration_seconds,
            raw=payload,
        )
