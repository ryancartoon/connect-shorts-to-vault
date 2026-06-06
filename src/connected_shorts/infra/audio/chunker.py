"""Audio chunking for large files (e.g. before ASR upload).

Layer: infra  |  Exports: chunk_audio_if_needed.
Uses ffmpeg to split by duration when file size exceeds threshold.
Independent of any ASR provider — just operates on AudioFile.
"""

from __future__ import annotations

import math
from pathlib import Path

from connected_shorts.domain.schemas import AudioFile
from connected_shorts.infra.downloaders.base import resolve_bin
from connected_shorts.infra.process.runner import run_command


def _file_size_mb(path: Path) -> float:
    return path.stat().st_size / (1024 * 1024)


async def chunk_audio_if_needed(
    audio: AudioFile,
    *,
    max_audio_mb: int = 25,
    work_dir: Path,
) -> list[AudioFile]:
    """Split audio into chunks if it exceeds max_audio_mb.

    Returns:
        List of AudioFile chunks (or [audio] if no splitting needed).
    """
    size_mb = _file_size_mb(audio.path)
    if size_mb <= max_audio_mb:
        return [audio]

    # Estimate chunk duration based on bitrate
    duration = audio.duration_seconds or 1.0
    bitrate_bps = (size_mb * 1024 * 1024 * 8) / duration
    chunk_duration = (max_audio_mb * 1024 * 1024 * 8) / bitrate_bps
    chunk_duration = max(chunk_duration, 10.0)  # at least 10s chunks

    num_chunks = math.ceil(duration / chunk_duration)
    ffmpeg_bin = resolve_bin("ffmpeg")
    chunks: list[AudioFile] = []

    work_dir.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240

    for i in range(num_chunks):
        start = i * chunk_duration
        out_path = work_dir / f"{audio.path.stem}_chunk_{i:03d}{audio.path.suffix}"
        # Stream-copy: no re-encoding (input is already ASR-optimized).
        cmd = [
            str(ffmpeg_bin),
            "-y",
            "-i",
            str(audio.path),
            "-vn",
            "-c:a",
            "copy",
            "-ss",
            str(start),
            "-t",
            str(chunk_duration),
            str(out_path),
        ]
        await run_command(cmd, timeout_seconds=120.0)
        chunks.append(
            AudioFile(
                path=out_path,
                format=audio.format,
                sample_rate_hz=audio.sample_rate_hz,
                duration_seconds=chunk_duration,
            )
        )

    return chunks
