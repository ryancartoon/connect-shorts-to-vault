"""Obsidian vault writer with frontmatter, wikilinks, and atomic writes.

Layer: infra  |  Exports: ObsidianVaultWriter.
Implements domain.protocols.KnowledgeWriter.
"""

from __future__ import annotations

import hashlib
import shutil
from datetime import datetime
from pathlib import Path

from connected_shorts.config import Config
from connected_shorts.domain.ids import slugify
from connected_shorts.domain.protocols import KnowledgeWriter
from connected_shorts.domain.schemas import KnowledgeNote
from connected_shorts.domain.templates import render_note
from connected_shorts.errors import StorageError


class ObsidianVaultWriter(KnowledgeWriter):
    """Write a KnowledgeNote into an Obsidian vault as a Markdown file."""

    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg

    async def write(self, note: KnowledgeNote) -> Path:
        vault = self._cfg.vault.path
        notes_dir = vault / self._cfg.vault.notes_subdir
        notes_dir.mkdir(parents=True, exist_ok=True)

        note_slug = self._slug_from_note(note)
        note_path = notes_dir / f"{note_slug}.md"

        template_dirs = [
            Path(__file__).parents[4] / "templates",
            Path.home() / ".openclaw" / "skills" / "connected-shorts" / "templates",
        ]
        template_name = self._cfg.vault.template

        md = render_note(
            note,
            template_name=template_name,
            template_dirs=template_dirs,
        )

        # Atomic write + dedup / backup handling
        note_path = self._write_file(note_path, md)

        # Ensure topic stubs exist
        self._ensure_topic_stubs(vault, note)

        return note_path

    def _slug_from_note(self, note: KnowledgeNote) -> str:
        title = note.source.title or note.source.video_id
        return slugify(title, max_length=60)

    def _write_file(self, note_path: Path, content: str) -> Path:
        policy = self._cfg.vault.overwrite_policy

        if note_path.exists():
            existing = note_path.read_text(encoding="utf-8")
            existing_hash = hashlib.sha256(existing.encode("utf-8")).hexdigest()
            new_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
            if existing_hash == new_hash:
                return note_path  # idempotent

            if policy == "skip":
                return note_path
            if policy == "fail":
                raise StorageError(
                    code="NOTE_EXISTS",
                    message=f"Note already exists and overwrite_policy=fail: {note_path}",
                    context={"path": str(note_path)},
                )
            if policy == "backup":
                ts = datetime.now().strftime("Y%m%d%H%M%S")
                bak = note_path.with_suffix(f".bak.{ts}.md")
                shutil.copy2(note_path, bak)
            # "overwrite" and "backup" both fall through to write

        # Atomic write
        tmp = note_path.with_suffix(f".tmp.{datetime.now().timestamp()}.md")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(note_path)
        return note_path

    def _ensure_topic_stubs(self, vault: Path, note: KnowledgeNote) -> None:
        topics_dir = vault / self._cfg.vault.topics_subdir
        if not topics_dir.exists():
            topics_dir.mkdir(parents=True, exist_ok=True)
        for topic in note.topics:
            stub = topics_dir / f"{topic}.md"
            if not stub.exists():
                stub.write_text(
                    f"# {topic}\n\nStub auto-created by connected-shorts.\n",
                    encoding="utf-8",
                )
