"""Wikilink and tag normalization utilities.

Layer: domain  |  Exports: normalize_tag, extract_wikilinks, infer_topic_links.
Pure logic; no I/O.
"""

from __future__ import annotations

import re


def normalize_tag(tag: str) -> str:
    """统一 tag 格式: 去掉首尾空白, 转小写, 空格改连字符.

    Examples:
        >>> normalize_tag("  AI Safety ")
        'ai-safety'
    """
    t = tag.strip().lower()
    t = re.sub(r"\s+", "-", t)
    return t


def extract_wikilinks(text: str) -> list[str]:
    """从文本中提取 Obsidian 双链 [[...]] 的目标.

    Examples:
        >>> extract_wikilinks("See [[Transformer]] and [[Attention Mechanism|attention]]")
        ['Transformer', 'Attention Mechanism']
    """
    links = []
    for m in re.finditer(r"\[\[([^\]]+)\]\]", text):
        link_text = m.group(1)
        target = link_text.split("|", 1)[0].strip()
        if target:
            links.append(target)
    return links


def infer_topic_links(topics: list[str]) -> list[str]:
    """把 topics 列表转为规范化双链目标名.

    每个 topic 会被 slugified 为适合文件名 / 链接名的格式,
    但保留中文(区别于英文 tags 的连字符化).

    Examples:
        >>> infer_topic_links(["AI Safety", "transformer 原理"])
        ['AI Safety', 'transformer 原理']
    """
    seen: set[str] = set()
    out: list[str] = []
    for raw in topics:
        topic = raw.strip()
        if topic and topic not in seen:
            seen.add(topic)
            out.append(topic)
    return out
