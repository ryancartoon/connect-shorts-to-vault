"""Plain Markdown notes writer.

Layer: infra  |  Exports: NotesWriter.
Implements domain.protocols.KnowledgeWriter.

Organization:
    <output.dir>/<notes_subdir>/{platform}_{author_slug}/{YYYY-MM}.md

Each video is one Markdown section inside its monthly file, delimited by
cshorts HTML-comment markers (see domain/month_writer.py).
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from connected_shorts.config import Config
from connected_shorts.domain.ids import month_str
from connected_shorts.domain.month_writer import NoteAlreadyExistsError, merge_month_file
from connected_shorts.domain.path_planner import plan_month_file_path
from connected_shorts.domain.protocols import KnowledgeWriter
from connected_shorts.domain.schemas import KnowledgeNote
from connected_shorts.domain.templates import render_month_header, render_section
from connected_shorts.errors import StorageError


class NotesWriter(KnowledgeWriter):
    """Write a KnowledgeNote as a section inside a monthly Markdown file."""

    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg

    async def write(self, note: KnowledgeNote) -> Path:
        notes_root = self._cfg.output.dir / self._cfg.output.notes_subdir
        target = plan_month_file_path(note, notes_root=notes_root)
        target.parent.mkdir(parents=True, exist_ok=True)

        template_dirs = _template_dirs()

        # Render the new section body
        section_body = render_section(
            note,
            template_name=self._cfg.output.section_template,
            template_dirs=template_dirs,
        )

        # Compute month string from the same field as path_planner
        pub_dt = note.source.published_at or note.ingested_at
        header = render_month_header(
            platform=note.source.platform,
            author_display=note.source.author or "unknown",
            month=month_str(pub_dt),
            template_name=self._cfg.output.month_template,
            template_dirs=template_dirs,
        )

        existing = target.read_text(encoding="utf-8") if target.exists() else ""

        try:
            new_content = merge_month_file(
                existing_content=existing,
                new_section_body=section_body,
                video_id=note.source.video_id,
                published_at=note.source.published_at,
                header_if_new=header,
                on_duplicate="error",
                file_path=str(target),
            )
        except NoteAlreadyExistsError as exc:
            raise StorageError(
                code="NOTE_EXISTS",
                message=(
                    f"Video already ingested into {exc.file_path} "
                    f"(video_id={exc.video_id}). Refusing to overwrite."
                ),
                context={"video_id": exc.video_id, "file_path": exc.file_path},
            ) from exc

        _atomic_write(target, new_content)
        return target


def _template_dirs() -> list[Path]:
    """Search order: bundled templates, then user-level override."""
    return [
        Path(__file__).parents[4] / "templates",
        Path.home() / ".config" / "connected-shorts" / "templates",
    ]


def _atomic_write(target: Path, content: str) -> None:
    tmp = target.with_suffix(f"{target.suffix}.tmp.{datetime.now().timestamp()}")
    tmp.write_text(content, encoding="utf-8")
    with tmp.open("rb") as f:
        os.fsync(f.fileno())
    tmp.replace(target)
