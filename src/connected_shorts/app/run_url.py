"""Use case: run end-to-end ingestion without LLM processing.

Layer: app  |  Exports: run_url.
Orchestrates ingest → write-note using transcript as placeholder summary.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import structlog

from connected_shorts.app.ingest_url import ingest_url
from connected_shorts.app.write_note import write_note
from connected_shorts.config import Config
from connected_shorts.domain.schemas import KnowledgeNote, VideoMetadata

log = structlog.get_logger(__name__)


async def run_url(
    url: str,
    *,
    config: Config,
    work_dir: Path | None = None,
    no_asr: bool = False,
) -> dict[str, Any]:
    """Run end-to-end: ingest URL → write note with transcript as summary.

    Returns:
        dict with keys: ok (bool), note_path (str), video_id (str).

    Raises:
        StorageError(code=NOTE_EXISTS) if already ingested.
        DownloaderError, AudioError, AsrError on pipeline failures.
    """
    log.info("run.start", url=url)

    # Step 1: Ingest
    ingest_result = await ingest_url(
        url,
        config=config,
        work_dir=work_dir,
        no_asr=no_asr,
    )

    if not ingest_result.get("ok"):
        log.error("run.ingest_failed", result=ingest_result)
        return ingest_result

    # Step 2: Build KnowledgeNote from ingest result
    meta = ingest_result["metadata"]
    transcript_data = ingest_result.get("transcript")
    transcript_text = transcript_data["text"] if transcript_data else ""

    source = VideoMetadata(
        platform=meta["platform"],
        url=meta["url"],
        raw_url=meta["raw_url"],
        video_id=meta["video_id"],
        title=meta.get("title"),
        author=meta.get("author"),
        author_id=meta.get("author_id"),
        published_at=datetime.fromisoformat(meta["published_at"])
        if meta.get("published_at")
        else None,
        duration_seconds=meta.get("duration_seconds"),
        description=meta.get("description"),
        tags=meta.get("tags", []),
    )

    note = KnowledgeNote(
        source=source,
        transcript=transcript_text,
        summary=transcript_text,  # placeholder: transcript = summary
        key_points=[],
        topics=[],
        auto_tags=[],
        user_tags=[],
        related_notes=[],
        ingested_at=datetime.now(UTC),
    )

    # Step 3: Write note
    write_result = await write_note(note, config=config)
    log.info("run.done", note_path=write_result["note_path"], video_id=write_result["video_id"])

    return write_result
