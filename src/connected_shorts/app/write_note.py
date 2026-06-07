"""Use case: write a structured knowledge note to the vault.

Layer: app  |  Exports: write_note.
Orchestrates vault writer + index update.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import structlog

from connected_shorts.config import Config
from connected_shorts.domain.schemas import KnowledgeNote
from connected_shorts.infra.storage.index_jsonl import JsonlIndex
from connected_shorts.infra.storage.obsidian import ObsidianVaultWriter

log = structlog.get_logger(__name__)


async def write_note(note: KnowledgeNote, *, config: Config) -> dict[str, Any]:
    """Write a KnowledgeNote into the Obsidian vault.

    Returns:
        dict with keys: ok (bool), note_path (str), was_update (bool), links_created (list).
    """
    log.info(
        "write_note.start",
        vault=str(config.vault.path),
        title=note.source.title,
        url=str(note.source.url),
        topics=note.topics,
    )

    writer = ObsidianVaultWriter(config)
    note_path: Path = await writer.write(note)

    index = JsonlIndex(config)
    index.upsert(str(note.source.url), str(note_path))

    log.info(
        "write_note.done",
        note_path=str(note_path),
        links_created=len(note.topics),
    )

    return {
        "ok": True,
        "note_path": str(note_path),
        "was_update": False,
        "links_created": [f"[[{t}]]" for t in note.topics],
    }
