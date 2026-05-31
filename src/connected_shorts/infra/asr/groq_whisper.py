"""Groq Whisper ASR provider.

Layer: infra  |  Exports: GroqWhisperAsrProvider.
"""

from __future__ import annotations

from connected_shorts.infra.asr.openai_compat import OpenAiCompatAsrProvider


class GroqWhisperAsrProvider(OpenAiCompatAsrProvider):
    name = "groq_whisper"
    _default_base_url = "https://api.groq.com/openai/v1"
    _default_model = "whisper-large-v3"
