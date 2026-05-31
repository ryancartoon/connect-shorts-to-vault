# Layer: domain  | Exports: schemas, protocols, ids, links, templates
from connected_shorts.domain.ids import normalize_url, slugify, url_hash
from connected_shorts.domain.links import extract_wikilinks, infer_topic_links, normalize_tag
from connected_shorts.domain.protocols import (
    AsrProvider,
    AudioExtractor,
    Downloader,
    Index,
    KnowledgeWriter,
)
from connected_shorts.domain.schemas import (
    AudioFile,
    KnowledgeNote,
    Platform,
    RawDownload,
    Transcript,
    TranscriptSegment,
    VideoMetadata,
)
from connected_shorts.domain.templates import render_note

__all__ = [
    "AsrProvider",
    "AudioExtractor",
    "AudioFile",
    "Downloader",
    "Index",
    "KnowledgeNote",
    "KnowledgeWriter",
    "Platform",
    "RawDownload",
    "Transcript",
    "TranscriptSegment",
    "VideoMetadata",
    "extract_wikilinks",
    "infer_topic_links",
    "normalize_tag",
    "normalize_url",
    "render_note",
    "slugify",
    "url_hash",
]
