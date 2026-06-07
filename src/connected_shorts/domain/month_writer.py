"""Parse, merge, and re-emit a monthly notes file.

Layer: domain  |  Exports: merge_month_file, MonthFile, NoteAlreadyExists.
Pure logic; no I/O.

Each video note is a Markdown section delimited by HTML comment markers:

    <!-- cshorts:video_id=7647... published_at=2026-06-04T19:48:26 -->
    ## Title
    ...section body...
    <!-- cshorts:/video_id=7647... -->

The file as a whole is rebuilt every write: header + sections sorted by
published_at DESC. User edits *inside* a section are preserved as long as the
markers are intact (we re-render only when re-ingesting the same video_id).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

# Marker format. Keep stable — parsing depends on it.
_OPEN_MARKER_RE = re.compile(
    r"<!--\s*cshorts:video_id=(?P<video_id>[^\s]+)"
    r"(?:\s+published_at=(?P<published_at>\S+))?\s*-->"
)
_CLOSE_MARKER_TPL = "<!-- cshorts:/video_id={video_id} -->"
_OPEN_MARKER_TPL = "<!-- cshorts:video_id={video_id} published_at={published_at} -->"


class NoteAlreadyExistsError(Exception):
    """Raised when a video_id already exists in the target month file."""

    def __init__(self, video_id: str, file_path: str) -> None:
        super().__init__(f"video_id={video_id} already in {file_path}")
        self.video_id = video_id
        self.file_path = file_path


@dataclass(slots=True)
class Section:
    """One video's rendered section, including its markers."""

    video_id: str
    published_at: datetime | None
    body: str  # full text between markers (no markers themselves)

    def render(self) -> str:
        pub = self.published_at.isoformat() if self.published_at else "null"
        return (
            _OPEN_MARKER_TPL.format(video_id=self.video_id, published_at=pub)
            + "\n"
            + self.body.strip("\n")
            + "\n"
            + _CLOSE_MARKER_TPL.format(video_id=self.video_id)
        )


@dataclass(slots=True)
class MonthFile:
    """Parsed in-memory representation of a monthly notes file."""

    header: str  # text before the first section marker
    sections: list[Section] = field(default_factory=list)

    def render(self) -> str:
        # Sections sorted DESC by published_at; None goes last.
        sorted_sections = sorted(
            self.sections,
            key=_sort_key,
        )
        parts = [self.header.rstrip("\n")] if self.header.strip() else []
        parts.extend(s.render() for s in sorted_sections)
        return "\n\n".join(parts) + "\n"

    def find(self, video_id: str) -> Section | None:
        for s in self.sections:
            if s.video_id == video_id:
                return s
        return None

    def upsert(self, section: Section) -> bool:
        """Insert or replace. Returns True if replaced an existing section."""
        for i, s in enumerate(self.sections):
            if s.video_id == section.video_id:
                self.sections[i] = section
                return True
        self.sections.append(section)
        return False


def _sort_key(s: Section) -> tuple[int, float]:
    """DESC by published_at; None sinks to the bottom.

    Returns (none_flag, -unix_timestamp). Negative ts → DESC sort with default ascending.
    """
    if s.published_at is None:
        return (1, 0.0)
    # Normalize to a numeric value; works for both naive and aware datetimes
    # because we compare same-type only after the (1, ...) bucket above.
    ts = s.published_at.timestamp()
    return (0, -ts)


def parse_month_file(content: str) -> MonthFile:
    """Parse an existing month file into header + sections.

    Tolerates manual edits: anything before the first open-marker is treated
    as header; sections without a close-marker are skipped (corrupt).
    """
    matches = list(_OPEN_MARKER_RE.finditer(content))
    if not matches:
        return MonthFile(header=content, sections=[])

    header = content[: matches[0].start()]
    sections: list[Section] = []

    for i, m in enumerate(matches):
        video_id = m.group("video_id")
        pub_raw = m.group("published_at")
        pub_dt: datetime | None = None
        if pub_raw and pub_raw != "null":
            try:
                pub_dt = datetime.fromisoformat(pub_raw)
            except ValueError:
                pub_dt = None

        close_marker = _CLOSE_MARKER_TPL.format(video_id=video_id)
        body_start = m.end()
        close_idx = content.find(close_marker, body_start)
        if close_idx < 0:
            # corrupt: missing close marker; stop parsing here
            break

        body = content[body_start:close_idx].strip("\n")
        sections.append(Section(video_id=video_id, published_at=pub_dt, body=body))

        # next match must be after this close marker
        next_start = close_idx + len(close_marker)
        if i + 1 < len(matches) and matches[i + 1].start() < next_start:
            # overlapping marker — should not happen, but be safe
            break

    return MonthFile(header=header, sections=sections)


def merge_month_file(
    *,
    existing_content: str,
    new_section_body: str,
    video_id: str,
    published_at: datetime | None,
    header_if_new: str,
    on_duplicate: str = "error",
    file_path: str = "<unknown>",
) -> str:
    """Merge a new section into the month file content.

    Args:
        existing_content: 现有文件内容 (空字符串表示文件不存在).
        new_section_body: 新 section 的 markdown 正文 (不含 markers).
        video_id: 视频唯一 ID, 作为去重键.
        published_at: 视频发布时间, 用于排序.
        header_if_new: 文件不存在时使用的 header.
        on_duplicate: "error" | "update" | "skip"
            - error: 抛 NoteAlreadyExistsError
            - update: 替换已有 section
            - skip: 保留原 section, 返回原内容
        file_path: 仅用于错误信息.

    Returns:
        合并后的完整 markdown 文本.
    """
    mf = parse_month_file(existing_content) if existing_content else MonthFile(header=header_if_new)
    if not mf.header.strip():
        mf.header = header_if_new

    existing = mf.find(video_id)
    if existing is not None:
        if on_duplicate == "error":
            raise NoteAlreadyExistsError(video_id=video_id, file_path=file_path)
        if on_duplicate == "skip":
            return mf.render()
        # on_duplicate == "update" falls through to upsert

    mf.upsert(Section(video_id=video_id, published_at=published_at, body=new_section_body))
    return mf.render()
