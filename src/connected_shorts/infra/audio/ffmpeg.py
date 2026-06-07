"""Audio extraction via ffmpeg.

Layer: infra  |  Exports: FfmpegAudioExtractor.
Implements domain.protocols.AudioExtractor.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from connected_shorts.config import Config
from connected_shorts.domain.protocols import AudioExtractor
from connected_shorts.domain.schemas import AudioFile
from connected_shorts.infra.downloaders.base import resolve_bin
from connected_shorts.infra.process.runner import run_command


class FfmpegAudioExtractor(AudioExtractor):
    """Extract audio track from a video file using ffmpeg."""

    def __init__(self, cfg: Config | None = None) -> None:
        self._cfg = cfg

    async def extract(self, video_path: Path, out_dir: Path) -> AudioFile:
        os.makedirs(out_dir, exist_ok=True)  # noqa: PTH103

        audio_cfg = self._cfg.audio if self._cfg else None
        container = audio_cfg.container if audio_cfg else "mp3"
        codec = audio_cfg.codec if audio_cfg else "libmp3lame"
        bitrate = audio_cfg.bitrate if audio_cfg else "32k"
        sample_rate = audio_cfg.sample_rate_hz if audio_cfg else 16000
        channels = audio_cfg.channels if audio_cfg else 1

        out_path = out_dir / f"{video_path.stem}.{container}"

        ffmpeg_cfg = self._cfg.downloaders.get("ffmpeg") if self._cfg else None
        ffmpeg_bin = resolve_bin("ffmpeg", ffmpeg_cfg)
        timeout = (ffmpeg_cfg.timeout_seconds if ffmpeg_cfg else None) or 60

        cmd = [
            str(ffmpeg_bin),
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-c:a",
            codec,
            "-b:a",
            bitrate,
            "-ar",
            str(sample_rate),
            "-ac",
            str(channels),
            str(out_path),
        ]

        result = await run_command(cmd, timeout_seconds=float(timeout))
        stderr = result["stderr"]

        # Parse duration from stderr
        duration = _parse_duration(stderr)

        return AudioFile(
            path=out_path,
            format=container,
            sample_rate_hz=sample_rate,
            duration_seconds=duration,
        )


def _parse_duration(stderr: str) -> float:
    """Heuristic: extract Duration from ffmpeg stderr."""
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", stderr)
    if m:
        h, mn, s = m.groups()
        return int(h) * 3600 + int(mn) * 60 + float(s)
    return 0.0
