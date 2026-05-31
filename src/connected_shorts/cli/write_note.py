"""CLI entry: write a knowledge note into the Obsidian vault.

Contract: see Agent.md §4.2.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Annotated

import structlog
import typer

from connected_shorts.app.write_note import write_note
from connected_shorts.config import load_config
from connected_shorts.domain.schemas import KnowledgeNote
from connected_shorts.domain.templates import render_note
from connected_shorts.errors import ConnectedShortsError
from connected_shorts.logging_setup import configure_logging

app = typer.Typer(add_completion=False, help="Write a KnowledgeNote (JSON payload) to the vault.")


@app.command()
def main(
    payload: Annotated[str, typer.Option(help="Path to KnowledgeNote JSON file.")],
    vault: Annotated[str | None, typer.Option(help="Override vault path.")] = None,
    template: Annotated[str | None, typer.Option(help="Override template name.")] = None,
    dry_run: Annotated[bool, typer.Option(help="Render only; do not write.")] = False,
) -> None:
    """Read a KnowledgeNote JSON and write it to the vault."""
    cfg = load_config()
    configure_logging(log_level=cfg.log_level, log_dir=cfg.log_dir)
    log = structlog.get_logger("cli.write_note")

    try:
        if vault:
            cfg.vault.path = Path(vault)
        if template:
            cfg.vault.template = template

        payload_path = Path(payload)
        if not payload_path.exists():
            raise typer.BadParameter(f"Payload file not found: {payload}")

        data = json.loads(payload_path.read_text(encoding="utf-8"))
        note = KnowledgeNote.model_validate(data)

        if dry_run:
            template_dirs = [
                Path(__file__).parents[3] / "templates",
                Path.home() / ".openclaw" / "skills" / "connected-shorts" / "templates",
            ]
            md = render_note(note, template_name=cfg.vault.template, template_dirs=template_dirs)
            print(md)
            return

        result = asyncio.run(write_note(note, config=cfg))
        print(json.dumps(result, ensure_ascii=False))
    except ConnectedShortsError as exc:
        log.error("write_note.failed", code=exc.info.code, message=exc.info.message)
        error_payload = {
            "ok": False,
            "error": exc.to_dict(),
        }
        print(json.dumps(error_payload, ensure_ascii=False), file=sys.stderr)
        raise typer.Exit(code=1) from exc
    except Exception as exc:
        log.exception("write_note.unexpected_error")
        error_payload = {
            "ok": False,
            "error": {"code": "UNEXPECTED", "message": str(exc), "context": {}},
        }
        print(json.dumps(error_payload, ensure_ascii=False), file=sys.stderr)
        raise typer.Exit(code=2) from exc


if __name__ == "__main__":
    app()
