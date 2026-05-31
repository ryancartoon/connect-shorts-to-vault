"""Tests: domain ID utilities.

Layer: domain (unit test).
"""

from __future__ import annotations

from connected_shorts.domain.ids import normalize_url, slugify, url_hash


class TestSlugify:
    def test_basic(self) -> None:
        assert slugify("Hello World") == "hello-world"

    def test_chinese_characters_preserved(self) -> None:
        result = slugify("Transformer 原理 #1")
        assert "原理" in result
        assert "transformer" in result

    def test_emoji_removed(self) -> None:
        result = slugify("Hello 😀 World")
        assert result == "hello-world"

    def test_max_length(self) -> None:
        result = slugify("a" * 100, max_length=20)
        assert len(result) <= 20

    def test_empty_becomes_untitled(self) -> None:
        assert slugify("  ") == "untitled"


class TestNormalizeUrl:
    def test_strips_utm(self) -> None:
        result = normalize_url("https://example.com/page?utm_source=abc&keep=1")
        assert "utm_source" not in result
        assert "keep=1" in result

    def test_no_tracking_params(self) -> None:
        url = "https://v.douyin.com/xxxxx/"
        assert normalize_url(url) == url

    def test_strips_share_params(self) -> None:
        result = normalize_url("https://example.com?from=wechat&share_source=copy")
        assert "from=" not in result
        assert "share_source=" not in result


class TestUrlHash:
    def test_consistent(self) -> None:
        h1 = url_hash("https://example.com/video")
        h2 = url_hash("https://example.com/video")
        assert h1 == h2

    def test_normalizes_before_hash(self) -> None:
        h1 = url_hash("https://example.com/video?utm_source=abc")
        h2 = url_hash("https://example.com/video")
        assert h1 == h2

    def test_different_urls_different_hash(self) -> None:
        h1 = url_hash("https://example.com/a")
        h2 = url_hash("https://example.com/b")
        assert h1 != h2

    def test_hex_length(self) -> None:
        assert len(url_hash("https://example.com")) == 16
