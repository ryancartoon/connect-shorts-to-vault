"""Tests: domain link utilities.

Layer: domain (unit test).
"""

from __future__ import annotations

from connected_shorts.domain.links import extract_wikilinks, infer_topic_links, normalize_tag


class TestNormalizeTag:
    def test_strip_and_lower(self) -> None:
        assert normalize_tag("  AI Safety ") == "ai-safety"

    def test_whitespace_to_hyphen(self) -> None:
        assert normalize_tag("machine learning") == "machine-learning"

    def test_already_normalized(self) -> None:
        assert normalize_tag("test") == "test"


class TestExtractWikilinks:
    def test_simple_link(self) -> None:
        assert extract_wikilinks("[[Transformer]]") == ["Transformer"]

    def test_link_with_alias(self) -> None:
        assert extract_wikilinks("[[Attention Mechanism|attention]]") == ["Attention Mechanism"]

    def test_multiple_links(self) -> None:
        result = extract_wikilinks("See [[A]] and [[B]]")
        assert result == ["A", "B"]

    def test_no_links(self) -> None:
        assert extract_wikilinks("plain text") == []


class TestInferTopicLinks:
    def test_basic(self) -> None:
        assert infer_topic_links(["AI Safety", "ML"]) == ["AI Safety", "ML"]

    def test_dedup(self) -> None:
        assert infer_topic_links(["AI", "AI", "ML"]) == ["AI", "ML"]

    def test_strips_whitespace(self) -> None:
        assert infer_topic_links(["  AI  "]) == ["AI"]

    def test_empty_input(self) -> None:
        assert infer_topic_links([]) == []
