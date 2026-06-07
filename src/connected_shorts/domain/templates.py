"""Markdown template rendering.

Layer: domain  |  Exports: render_section, render_month_header.
Pure logic; wraps Jinja2 (a core dependency).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from connected_shorts.domain.schemas import KnowledgeNote


def _default_env(template_dirs: list[Path]) -> Environment:
    return Environment(
        loader=FileSystemLoader([str(d) for d in template_dirs]),
        autoescape=select_autoescape(default_for_string=False),
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _fmt_dt(dt: Any) -> str:
    if dt is None:
        return "unknown"
    return dt.isoformat() if hasattr(dt, "isoformat") else str(dt)


def render_section(
    note: KnowledgeNote,
    *,
    template_name: str,
    template_dirs: list[Path],
) -> str:
    """渲染一个视频的 markdown section (不含 cshorts marker, 由 month_writer 包).

    Args:
        note: 结构化笔记.
        template_name: 模板文件名 (默认 "section.md.j2").
        template_dirs: 模板搜索路径列表.

    Returns:
        section markdown 文本.
    """
    env = _default_env(template_dirs)
    template = env.get_template(template_name)

    ctx: dict[str, Any] = {
        "source": note.source.model_dump(mode="json", by_alias=True),
        "transcript": note.transcript,
        "summary": note.summary,
        "key_points": note.key_points,
        "topics": note.topics,
        "auto_tags": note.auto_tags,
        "user_tags": note.user_tags,
        "related_notes": note.related_notes,
        "published_at_display": _fmt_dt(note.source.published_at),
        "ingested_at_display": _fmt_dt(note.ingested_at),
    }
    return template.render(ctx)


def render_month_header(
    *,
    platform: str,
    author_display: str,
    month: str,
    template_name: str,
    template_dirs: list[Path],
) -> str:
    """渲染月度文件的 header (文件首次创建时用).

    Args:
        platform: 平台名.
        author_display: 显示用的作者名 (原始, 未 slug).
        month: YYYY-MM 字符串.
    """
    env = _default_env(template_dirs)
    template = env.get_template(template_name)
    return template.render(
        platform=platform,
        author_display=author_display,
        month=month,
    )
