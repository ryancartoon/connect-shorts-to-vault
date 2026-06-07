"""Tests: domain month writer.

Layer: domain (unit test).
"""

from __future__ import annotations

from datetime import datetime

import pytest

from connected_shorts.domain.month_writer import (
    MonthFile,
    NoteAlreadyExistsError,
    Section,
    merge_month_file,
    parse_month_file,
)


class TestParseMonthFile:
    def test_empty(self) -> None:
        mf = parse_month_file("")
        assert mf.header == ""
        assert mf.sections == []

    def test_header_only(self) -> None:
        mf = parse_month_file("# Header\n\nSome intro.")
        assert "# Header" in mf.header
        assert mf.sections == []

    def test_single_section(self) -> None:
        raw = (
            "# Header\n\n"
            "<!-- cshorts:video_id=v1 published_at=2026-06-04T19:48:26 -->\n"
            "## Title\nBody\n"
            "<!-- cshorts:/video_id=v1 -->"
        )
        mf = parse_month_file(raw)
        assert len(mf.sections) == 1
        assert mf.sections[0].video_id == "v1"
        assert mf.sections[0].published_at == datetime(2026, 6, 4, 19, 48, 26)
        assert mf.sections[0].body == "## Title\nBody"

    def test_multi_section(self) -> None:
        raw = (
            "<!-- cshorts:video_id=v2 published_at=2026-06-03T10:00:00 -->\n"
            "## A\n"
            "<!-- cshorts:/video_id=v2 -->\n\n"
            "<!-- cshorts:video_id=v1 published_at=2026-06-04T19:48:26 -->\n"
            "## B\n"
            "<!-- cshorts:/video_id=v1 -->"
        )
        mf = parse_month_file(raw)
        assert len(mf.sections) == 2
        assert mf.sections[0].video_id == "v2"
        assert mf.sections[1].video_id == "v1"

    def test_corrupt_missing_close(self) -> None:
        raw = (
            "<!-- cshorts:video_id=v1 published_at=2026-06-04T19:48:26 -->\n"
            "## Title\nNo close marker"
        )
        mf = parse_month_file(raw)
        assert len(mf.sections) == 0  # stops parsing at corrupt section


class TestMonthFileRender:
    def test_sort_desc(self) -> None:
        mf = MonthFile(
            header="# H",
            sections=[
                Section(video_id="v1", published_at=datetime(2026, 6, 4), body="## A"),
                Section(video_id="v2", published_at=datetime(2026, 6, 5), body="## B"),
            ],
        )
        out = mf.render()
        # v2 (newer) should come before v1
        assert out.index("v2") < out.index("v1")

    def test_none_sinks_to_bottom(self) -> None:
        mf = MonthFile(
            header="",
            sections=[
                Section(video_id="v1", published_at=datetime(2026, 6, 4), body="A"),
                Section(video_id="v2", published_at=None, body="B"),
            ],
        )
        out = mf.render()
        assert out.index("v1") < out.index("v2")


class TestMergeMonthFile:
    def test_new_file(self) -> None:
        out = merge_month_file(
            existing_content="",
            new_section_body="## Title\nBody",
            video_id="v1",
            published_at=datetime(2026, 6, 4, 19, 48, 26),
            header_if_new="# Header\n",
            on_duplicate="error",
        )
        assert "# Header" in out
        assert "## Title" in out
        assert "<!-- cshorts:video_id=v1 published_at=2026-06-04T19:48:26 -->" in out
        assert "<!-- cshorts:/video_id=v1 -->" in out

    def test_append_new_section(self) -> None:
        existing = (
            "# H\n\n"
            "<!-- cshorts:video_id=v1 published_at=2026-06-04T19:48:26 -->\n"
            "## Old\n"
            "<!-- cshorts:/video_id=v1 -->"
        )
        out = merge_month_file(
            existing_content=existing,
            new_section_body="## New\n",
            video_id="v2",
            published_at=datetime(2026, 6, 5),
            header_if_new="# H\n",
            on_duplicate="error",
        )
        assert "## New" in out
        assert "## Old" in out
        # v2 (newer) should come first
        assert out.index("v2") < out.index("v1")

    def test_duplicate_error(self) -> None:
        existing = (
            "# H\n\n"
            "<!-- cshorts:video_id=v1 published_at=2026-06-04T19:48:26 -->\n"
            "## Old\n"
            "<!-- cshorts:/video_id=v1 -->"
        )
        with pytest.raises(NoteAlreadyExistsError):
            merge_month_file(
                existing_content=existing,
                new_section_body="## New\n",
                video_id="v1",
                published_at=datetime(2026, 6, 5),
                header_if_new="# H\n",
                on_duplicate="error",
            )

    def test_duplicate_update(self) -> None:
        existing = (
            "# H\n\n"
            "<!-- cshorts:video_id=v1 published_at=2026-06-04T19:48:26 -->\n"
            "## Old\n"
            "<!-- cshorts:/video_id=v1 -->"
        )
        out = merge_month_file(
            existing_content=existing,
            new_section_body="## Updated\n",
            video_id="v1",
            published_at=datetime(2026, 6, 5),
            header_if_new="# H\n",
            on_duplicate="update",
        )
        assert "## Updated" in out
        assert "## Old" not in out

    def test_duplicate_skip(self) -> None:
        existing = (
            "# H\n\n"
            "<!-- cshorts:video_id=v1 published_at=2026-06-04T19:48:26 -->\n"
            "## Old\n"
            "<!-- cshorts:/video_id=v1 -->"
        )
        out = merge_month_file(
            existing_content=existing,
            new_section_body="## New\n",
            video_id="v1",
            published_at=datetime(2026, 6, 5),
            header_if_new="# H\n",
            on_duplicate="skip",
        )
        assert "## Old" in out
        assert "## New" not in out
