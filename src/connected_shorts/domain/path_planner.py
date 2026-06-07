"""Compute the on-disk path for a KnowledgeNote.

Layer: domain  |  Exports: plan_month_file_path.
Pure logic; no I/O. Decides folder/filename based on note metadata only.
"""

from __future__ import annotations

from pathlib import Path

from connected_shorts.domain.ids import folder_slug, month_str
from connected_shorts.domain.schemas import KnowledgeNote


def plan_month_file_path(note: KnowledgeNote, *, notes_root: Path) -> Path:
    """根据笔记的 platform/author/published_at 计算月度文件路径.

    路径形态: <notes_root>/{platform}_{author_slug}/{YYYY-MM}.md

    若 published_at 缺失, 退化使用 ingested_at 的月份.

    Args:
        note: 结构化笔记.
        notes_root: 笔记根目录 (例: <output_dir>/Notes).

    Returns:
        绝对路径 (未实际创建文件).
    """
    folder = folder_slug(note.source.platform, note.source.author)
    pub_dt = note.source.published_at or note.ingested_at
    return notes_root / folder / f"{month_str(pub_dt)}.md"
