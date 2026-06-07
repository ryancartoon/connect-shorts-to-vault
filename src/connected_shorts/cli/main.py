"""CLI entry: root command, mounts all subcommands.

Usage:
    cshorts ingest --url <URL>
    cshorts write-note --payload note.json
    cshorts run --url <URL>
    cshorts doctor
    cshorts reindex

Contract: see docs/workflow.md.
"""

from __future__ import annotations

import typer

from connected_shorts import __version__
from connected_shorts.cli.doctor import main as doctor_main
from connected_shorts.cli.ingest import main as ingest_main
from connected_shorts.cli.reindex import main as reindex_main
from connected_shorts.cli.run import main as run_main
from connected_shorts.cli.write_note import main as write_note_main

app = typer.Typer(
    add_completion=False,
    help=f"connected-shorts v{__version__} — short-video URL → Obsidian knowledge note.",
    no_args_is_help=True,
)

app.command(name="ingest", help="Download a video, extract audio, run ASR. Emits JSON to stdout.")(
    ingest_main
)
app.command(name="write-note", help="Write a KnowledgeNote JSON payload into the vault.")(
    write_note_main
)
app.command(name="run", help="End-to-end: download, ASR, write note. No LLM processing.")(run_main)
app.command(name="doctor", help="Self-check the connected-shorts environment.")(doctor_main)
app.command(name="reindex", help="Rebuild the JSONL index from vault contents (Phase 2).")(
    reindex_main
)


if __name__ == "__main__":
    app()
