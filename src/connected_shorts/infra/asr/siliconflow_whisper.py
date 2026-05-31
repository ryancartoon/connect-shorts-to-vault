"""SiliconFlow Whisper ASR provider.

Layer: infra  |  Exports: SiliconflowWhisperAsrProvider.
"""

from __future__ import annotations

from connected_shorts.infra.asr.openai_compat import OpenAiCompatAsrProvider


class SiliconflowWhisperAsrProvider(OpenAiCompatAsrProvider):
    name = "siliconflow_whisper"
    _default_base_url = "https://api.siliconflow.cn/v1"
    _default_model = "FunAudioLLM/SenseVoiceSmall"
