"""Use case: write a structured knowledge note to the vault.

Layer: app  |  Exports: write_note.
Orchestrates vault writer + index update.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from connected_shorts.config import Config
from connected_shorts.domain.schemas import KnowledgeNote
from connected_shorts.infra.storage.index_jsonl import JsonlIndex
from connected_shorts.infra.storage.obsidian import ObsidianVaultWriter


async def write_note(note: KnowledgeNote, *, config: Config) -> dict[str, Any]:
    """Write a KnowledgeNote into the Obsidian vault.

    Returns:
        dict with keys: ok (bool), note_path (str), was_update (bool), links_created (list).
    """
    writer = ObsidianVaultWriter(config)
    note_path: Path = await writer.write(note)

    index = JsonlIndex(config)
    index.upsert(str(note.source.url), str(note_path))

    return {
        "ok": True,
        "note_path": str(note_path),
        "was_update": False,
        "links_created": [f"[[{t}]]" for t in note.topics],
    }
