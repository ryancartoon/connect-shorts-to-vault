"""Use case: ingest a short-video URL.

Layer: app  |  Exports: ingest_url.
Orchestrates downloader -> audio extractor -> ASR.
Pure async function; no CLI concerns.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import structlog

from connected_shorts.config import Config
from connected_shorts.domain.protocols import AsrProvider, AudioExtractor
from connected_shorts.domain.schemas import AudioFile, RawDownload, Transcript
from connected_shorts.errors import AsrError, ConfigError
from connected_shorts.infra.asr.dashscope_qwen import DashscopeQwenAsrProvider
from connected_shorts.infra.asr.groq_whisper import GroqWhisperAsrProvider
from connected_shorts.infra.asr.openai_whisper import OpenAiWhisperAsrProvider
from connected_shorts.infra.asr.siliconflow_whisper import SiliconflowWhisperAsrProvider
from connected_shorts.infra.audio.chunker import chunk_audio_if_needed
from connected_shorts.infra.audio.ffmpeg import FfmpegAudioExtractor
from connected_shorts.infra.downloaders._registry import create_default_router
from connected_shorts.infra.downloaders.router import Router

log = structlog.get_logger(__name__)


def _get_asr_provider(cfg: Config) -> AsrProvider:
    """Factory: create an AsrProvider from config."""
    asr_cfg = cfg.asr
    provider = asr_cfg.provider
    if provider == "dashscope_qwen":
        return DashscopeQwenAsrProvider(asr_cfg)
    if provider == "openai_whisper":
        return OpenAiWhisperAsrProvider(asr_cfg)
    if provider == "groq_whisper":
        return GroqWhisperAsrProvider(asr_cfg)
    if provider == "siliconflow_whisper":
        return SiliconflowWhisperAsrProvider(asr_cfg)
    raise ConfigError(
        code="UNKNOWN_ASR_PROVIDER",
        message=f"ASR provider not supported: {provider}",
        context={"provider": provider},
    )


async def ingest_url(
    url: str,
    *,
    config: Config,
    work_dir: Path | None = None,
    no_asr: bool = False,
    router: Router | None = None,
    audio_extractor: AudioExtractor | None = None,
    asr_provider: AsrProvider | None = None,
) -> dict[str, Any]:
    """Ingest a URL: download, extract audio, optionally transcribe.

    Args:
        url: Video URL to ingest.
        config: Application config.
        work_dir: Override work directory.
        no_asr: Skip ASR transcription.
        router: Optional Router override (for testing with fakes).
        audio_extractor: Optional AudioExtractor override (for testing with fakes).
        asr_provider: Optional ASR provider override (for testing with fakes).

    Returns:
        dict compatible with CLI stdout JSON schema.
    """
    wd = work_dir or config.work_dir
    wd.mkdir(parents=True, exist_ok=True)

    if router is None:
        router = create_default_router(config)
    downloader = router.match(url)
    log.info("ingest.download.start", url=url, downloader=downloader.name)

    raw: RawDownload = await downloader.download(url, wd)
    log.info(
        "ingest.download.done",
        url=url,
        video_path=str(raw.video_path),
        downloader=raw.downloader,
    )

    extractor: AudioExtractor = audio_extractor or FfmpegAudioExtractor(config)
    audio: AudioFile = await extractor.extract(raw.video_path, raw.work_dir / "audio")
    log.info("ingest.audio.done", audio_path=str(audio.path), duration=audio.duration_seconds)

    transcript: Transcript | None = None
    warnings: list[str] = []
    if not no_asr:
        asr: AsrProvider = asr_provider or _get_asr_provider(config)
        try:
            chunks = await chunk_audio_if_needed(
                audio,
                max_audio_mb=config.asr.max_audio_mb,
                work_dir=raw.work_dir / "chunks",
            )
            results: list[Transcript] = []
            for chunk in chunks:
                t = await asr.transcribe(chunk)
                results.append(t)
            transcript = Transcript(
                text="\n".join(r.text for r in results),
                language=results[0].language if results else None,
                provider=asr.name,
                duration_seconds=audio.duration_seconds,
                raw={},
            )
        except AsrError as exc:
            log.warning(
                "ingest.asr.failed",
                code=exc.info.code,
                message=exc.info.message,
                context=exc.info.context,
            )
            warnings.append(f"asr_failed: {exc.info.code} — {exc.info.message}")

    result: dict[str, Any] = {
        "ok": True,
        "metadata": {
            "platform": raw.metadata.platform,
            "url": str(raw.metadata.url),
            "raw_url": raw.metadata.raw_url,
            "video_id": raw.metadata.video_id,
            "title": raw.metadata.title,
            "author": raw.metadata.author,
            "author_id": raw.metadata.author_id,
            "published_at": raw.metadata.published_at.isoformat()
            if raw.metadata.published_at
            else None,
            "duration_seconds": raw.metadata.duration_seconds,
            "description": raw.metadata.description,
            "tags": raw.metadata.tags,
        },
        "video_path": str(raw.video_path),
        "audio_path": str(audio.path),
        "transcript": transcript.model_dump(mode="json", by_alias=True) if transcript else None,
        "work_dir": str(raw.work_dir),
        "downloader": raw.downloader,
    }
    if warnings:
        result["warnings"] = warnings
    return result
