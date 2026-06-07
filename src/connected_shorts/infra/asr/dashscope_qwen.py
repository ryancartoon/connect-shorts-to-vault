"""Dashscope Qwen ASR provider (qwen3-asr-flash).

Layer: infra  |  Exports: DashscopeQwenAsrProvider.
Uses the official dashscope SDK (AioMultiModalConversation).
NOT OpenAI-compatible; standalone implementation per Agent.md §6.6.5.
"""

from __future__ import annotations

from typing import Any

import dashscope
from dashscope.aigc.multimodal_conversation import AioMultiModalConversation

from connected_shorts.config import AsrConfig
from connected_shorts.domain.schemas import AudioFile, Transcript
from connected_shorts.errors import AsrError
from connected_shorts.infra.asr.base import BaseAsrProvider


class DashscopeQwenAsrProvider(BaseAsrProvider):
    name = "dashscope_qwen"

    def __init__(self, cfg: AsrConfig) -> None:
        super().__init__(cfg)
        if not cfg.api_key:
            raise AsrError(
                code="MISSING_API_KEY",
                message="API key required for dashscope_qwen",
                context={"provider": self.name},
            )
        self._api_key = cfg.api_key.get_secret_value()
        if cfg.base_url:
            dashscope.base_http_api_url = cfg.base_url

    async def _do_transcribe(
        self,
        audio: AudioFile,
        *,
        language: str | None = None,
        prompt: str | None = None,
    ) -> Transcript:
        audio_ref = f"file://{audio.path.resolve()}"
        messages: list[dict[str, Any]] = [
            {"role": "user", "content": [{"audio": audio_ref}]},
        ]
        if prompt:
            messages.append({"role": "system", "content": [{"text": prompt}]})

        asr_options: dict[str, Any] = {
            "enable_lid": True,
            **self._cfg.extra_options.get("asr_options", {}),
        }
        resolved_lang = language or self._cfg.language
        if resolved_lang:
            asr_options["language"] = resolved_lang

        resp = await AioMultiModalConversation.call(
            model=self._cfg.model,
            messages=messages,
            api_key=self._api_key,
            result_format="message",
            asr_options=asr_options,
        )

        if resp.status_code != 200:  # noqa: PLR2004
            raise AsrError(
                code="DASHSCOPE_HTTP",
                message=f"[{resp.status_code} {resp.code}] {resp.message}",
                context={
                    "request_id": resp.request_id,
                    "status_code": resp.status_code,
                    "dashscope_code": resp.code,
                    "audio_path": str(audio.path),
                },
            )

        parts = resp.output.choices[0].message.content
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        annotations = resp.output.choices[0].message.get("annotations", [])

        return Transcript(
            text=text,
            language=_lang_from_annotations(annotations),
            provider=f"dashscope:{self._cfg.model}",
            duration_seconds=audio.duration_seconds,
            raw={"request_id": resp.request_id, "annotations": annotations},
        )


def _lang_from_annotations(annotations: list[Any]) -> str | None:
    for ann in annotations:
        if isinstance(ann, dict) and "language" in ann:
            return str(ann["language"])
    return None
