"""Stable ID, slug generation, and URL normalization.

Layer: domain  |  Exports: slugify, normalize_url, url_hash.
Pure logic; no I/O.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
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
    code = ord(ch)
    return (
        ch.isalnum()
        or ch in " #-_.&"
        or _CJK_START <= code <= _CJK_END
        or _CJK_EXT_A_START <= code <= _CJK_EXT_A_END
        or _HIRAGANA_KATAKANA_START <= code <= _HIRAGANA_KATAKANA_END
        or _HANGUL_START <= code <= _HANGUL_END
    )


def slugify(title: str, *, max_length: int = 60) -> str:
    """把视频标题转为文件名安全的 slug.

    Args:
        title: 原始标题, 可包含中文, emoji, 空格.
        max_length: 截断长度, 按字符算(非字节).

    Returns:
        小写, 连字符分隔的 slug; 保留中文但去掉 emoji 与特殊符号.

    Examples:
        >>> slugify("Transformer 原理 #1")
        'transformer-原理-1'
        >>> slugify("hello  world!!", max_length=20)
        'hello-world'
    """
    # 1. NFKC 归一化
    text = unicodedata.normalize("NFKC", title)
    # 2. 去掉控制字符和不合法的文件名字符
    text = re.sub(r"[\x00-\x1f\x7f<>:\"/\\|?*]+", "", text)
    # 3. 只保留允许的字符
    text = "".join(ch for ch in text if _is_allowed_char(ch))
    # 4. 连续空白 / 标点 -> 单连字符
    text = re.sub(r"[\s\-_.#&]+", "-", text)
    # 5. 去掉前后连字符
    text = text.strip("-")
    # 6. 截断
    if len(text) > max_length:
        text = text[:max_length].rsplit("-", 1)[0]
    # 7. 统一小写(对 ASCII 部分), 但保留中文字符
    text = text.lower()
    # 8. 避免空 slug
    return text or "untitled"


def normalize_url(url: str) -> str:
    """去掉跟踪参数, 返回规范化 URL.

    Examples:
        >>> normalize_url("https://v.douyin.com/xxxxx/?utm_source=abc")
        'https://v.douyin.com/xxxxx/'
    """
    parsed = urlparse(url)
    # 常见跟踪参数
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
    """为 URL 生成短哈希(用于 JSONL 索引去重).

    Returns:
        16 字符的 hex SHA-256 前缀, 足够避免碰撞.
    """
    return hashlib.sha256(normalize_url(url).encode("utf-8")).hexdigest()[:16]
