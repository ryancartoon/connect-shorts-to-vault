"""Use case: write a structured knowledge note to the output directory.

Layer: app  |  Exports: write_note.
Orchestrates NotesWriter + JsonlIndex.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import structlog

from connected_shorts.config import Config
from connected_shorts.domain.schemas import KnowledgeNote
from connected_shorts.infra.storage.index_jsonl import JsonlIndex
from connected_shorts.infra.storage.notes_writer import NotesWriter

log = structlog.get_logger(__name__)


async def write_note(note: KnowledgeNote, *, config: Config) -> dict[str, Any]:
    """Write a KnowledgeNote into the output directory.

    Returns:
        dict with keys: ok (bool), note_path (str), video_id (str).

    Raises:
        StorageError(code=NOTE_EXISTS) if this video_id already exists in the
        target month file (intentional refusal to overwrite).
    """
    log.info(
        "write_note.start",
        output_dir=str(config.output.dir),
        title=note.source.title,
        url=str(note.source.url),
        video_id=note.source.video_id,
        platform=note.source.platform,
    )

    writer = NotesWriter(config)
    note_path: Path = await writer.write(note)

    index = JsonlIndex(config)
    index.upsert(
        str(note.source.url),
        str(note_path),
        platform=note.source.platform,
        author=note.source.author,
        video_id=note.source.video_id,
        published_at=note.source.published_at,
    )

    log.info(
        "write_note.done",
        note_path=str(note_path),
        video_id=note.source.video_id,
    )

    return {
        "ok": True,
        "note_path": str(note_path),
        "video_id": note.source.video_id,
    }
