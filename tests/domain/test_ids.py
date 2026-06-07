"""Tests: domain ID utilities.

Layer: domain (unit test).
"""

from __future__ import annotations

from connected_shorts.domain.ids import folder_slug, month_str, normalize_url, slugify, url_hash


class TestSlugify:
    def test_basic(self) -> None:
        assert slugify("Hello World") == "Hello_World"

    def test_chinese_characters_preserved(self) -> None:
        result = slugify("Transformer 原理 #1")
        assert result == "Transformer_原理_1"

    def test_emoji_removed(self) -> None:
        result = slugify("Hello 😀 World")
        assert result == "Hello_World"

    def test_max_length(self) -> None:
        result = slugify("a" * 100, max_length=20)
        assert len(result) <= 20

    def test_empty_becomes_untitled(self) -> None:
        assert slugify("  ") == "untitled"

    def test_parentheses_removed(self) -> None:
        result = slugify("主力行为学（杨宁）")  # noqa: RUF001
        assert result == "主力行为学杨宁"

    def test_only_allowed_chars(self) -> None:
        # All non-allowed chars removed; spaces → _; _ and - preserved
        result = slugify("Top 10 - 'Best' tricks!")
        assert result == "Top_10_-_Best_tricks"

    def test_unicode_punctuation_removed(self) -> None:
        result = slugify("明天，鲸落！")  # noqa: RUF001
        assert result == "明天鲸落"

    def test_dash_and_underscore_preserved(self) -> None:
        assert slugify("hello-world_again") == "hello-world_again"


class TestFolderSlug:
    def test_basic(self) -> None:
        assert folder_slug("douyin", "主力行为学（杨宁）") == "douyin_主力行为学杨宁"  # noqa: RUF001

    def test_none_author(self) -> None:
        assert folder_slug("bilibili", None) == "bilibili_unknown"

    def test_special_chars_in_author(self) -> None:
        assert folder_slug("youtube_shorts", "Some User!") == "youtube_shorts_Some_User"


class TestMonthStr:
    def test_iso_format(self) -> None:
        from datetime import datetime

        assert month_str(datetime(2026, 6, 4)) == "2026-06"
        assert month_str(datetime(2024, 1, 15)) == "2024-01"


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
