"""Stable ID, slug generation, and URL normalization.

Layer: domain  |  Exports: slugify, folder_slug, normalize_url, url_hash, month_str.
Pure logic; no I/O.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import datetime
from urllib.parse import parse_qs, urlencode, urlparse

# Unicode block ranges for allowed non-ASCII characters in slugs
_CJK_START = 0x4E00
_CJK_END = 0x9FFF
_CJK_EXT_A_START = 0x3400
_CJK_EXT_A_END = 0x4DBF
_HIRAGANA_KATAKANA_START = 0x3040
_HIRAGANA_KATAKANA_END = 0x30FF
_HANGUL_START = 0xAC00
_HANGUL_END = 0xD7AF


def _is_allowed_char(ch: str) -> bool:
    """允许的字符: 字母/数字/中日韩文字/-/_."""
    code = ord(ch)
    return (
        ch.isalnum()
        or ch in "-_"
        or _CJK_START <= code <= _CJK_END
        or _CJK_EXT_A_START <= code <= _CJK_EXT_A_END
        or _HIRAGANA_KATAKANA_START <= code <= _HIRAGANA_KATAKANA_END
        or _HANGUL_START <= code <= _HANGUL_END
    )


def slugify(text: str, *, max_length: int = 60, fallback: str = "untitled") -> str:
    """把任意文本转为文件系统安全的 slug.

    规则:
        - 保留: 中日韩文字、字母、数字、`-`、`_`
        - 空格 → `_`
        - 其他字符 → 删除
        - 多个连续的 `_` 或 `-` 合并为一个
        - 截断到 max_length (按字符)
        - 空结果 → fallback

    Args:
        text: 原始文本.
        max_length: 截断长度 (字符数, 非字节).
        fallback: 空结果时的兜底值.

    Examples:
        >>> slugify("Hello World")
        'Hello_World'
        >>> slugify("Top 10 - 'Best' tricks!")
        'Top_10_-_Best_tricks'
        >>> slugify("  ")
        'untitled'
    """
    # 1. NFKC 归一化
    s = unicodedata.normalize("NFKC", text)
    # 2. 空白先 → 单空格
    s = re.sub(r"\s+", " ", s).strip()
    # 3. 空格 → 下划线
    s = s.replace(" ", "_")
    # 4. 只保留允许的字符
    s = "".join(ch for ch in s if _is_allowed_char(ch))
    # 5. 合并连续的 _ 或 -
    s = re.sub(r"_+", "_", s)
    s = re.sub(r"-+", "-", s)
    # 6. 去掉首尾 _ 和 -
    s = s.strip("_-")
    # 7. 截断
    if len(s) > max_length:
        s = s[:max_length].rstrip("_-")
    return s or fallback


def folder_slug(platform: str, author: str | None) -> str:
    """生成 `{platform}_{author_slug}` 形式的文件夹名.

    Args:
        platform: 平台名 (douyin / bilibili / ...)
        author: 作者名, None 时用 "unknown"

    Examples:
        >>> folder_slug("douyin", "Author")
        'douyin_Author'
        >>> folder_slug("bilibili", None)
        'bilibili_unknown'
        >>> folder_slug("youtube_shorts", "Some User!")
        'youtube_shorts_Some_User'
    """
    author_part = slugify(author, fallback="unknown") if author else "unknown"
    return f"{platform}_{author_part}"


def month_str(dt: datetime) -> str:
    """格式化为 YYYY-MM.

    Examples:
        >>> from datetime import datetime
        >>> month_str(datetime(2026, 6, 4))
        '2026-06'
    """
    return dt.strftime("%Y-%m")


def normalize_url(url: str) -> str:
    """去掉跟踪参数, 返回规范化 URL.

    Examples:
        >>> normalize_url("https://v.douyin.com/xxxxx/?utm_source=abc")
        'https://v.douyin.com/xxxxx/'
    """
    parsed = urlparse(url)
    strip_keys = {
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "from",
        "share_source",
        "share_medium",
        "ts",
    }
    qs = parse_qs(parsed.query)
    filtered = {k: v for k, v in qs.items() if k not in strip_keys}
    query = urlencode(filtered, doseq=True)
    return parsed._replace(query=query).geturl()


def url_hash(url: str) -> str:
    """为 URL 生成短哈希 (用于 JSONL 索引去重).

    Returns:
        16 字符的 hex SHA-256 前缀, 足够避免碰撞.
    """
    return hashlib.sha256(normalize_url(url).encode("utf-8")).hexdigest()[:16]
