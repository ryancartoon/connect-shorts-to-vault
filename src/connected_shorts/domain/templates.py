"""Markdown template rendering.

Layer: domain  |  Exports: render_note.
Pure logic; wraps Jinja2 but keeps domain 层零外部依赖的约束
(Jinja2 被 pyproject.toml 列为核心依赖, 视为已批准).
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


def render_note(
    note: KnowledgeNote,
    *,
    template_name: str,
    template_dirs: list[Path],
    extra_context: dict[str, Any] | None = None,
) -> str:
    """把 KnowledgeNote 渲染为 Markdown 字符串.

    Args:
        note: 结构化笔记数据.
        template_name: 模板文件名(如 "note.md.j2").
        template_dirs: 模板搜索路径列表.
        extra_context: 额外注入模板的变量.

    Returns:
        完整 Markdown 文本.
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
        "ingested_at": note.ingested_at.isoformat(),
        "ingested_date": note.ingested_at.date().isoformat(),
    }
    if extra_context:
        ctx.update(extra_context)

    return template.render(ctx)
