"""OpenAI Whisper ASR provider.

Layer: infra  |  Exports: OpenAiWhisperAsrProvider.
"""

from __future__ import annotations

from connected_shorts.infra.asr.openai_compat import OpenAiCompatAsrProvider


class OpenAiWhisperAsrProvider(OpenAiCompatAsrProvider):
    name = "openai_whisper"
    _default_base_url = "https://api.openai.com/v1"
    _default_model = "whisper-1"
