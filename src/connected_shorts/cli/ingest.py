"""CLI entry: ingest a short-video URL.

Contract: see Agent.md §4.2 — stdout = single-line JSON.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Annotated

import structlog
import typer

from connected_shorts.app.ingest_url import ingest_url
from connected_shorts.config import load_config
from connected_shorts.errors import ConnectedShortsError
from connected_shorts.logging_setup import configure_logging

app = typer.Typer(
    add_completion=False,
    help="Download a short-video URL, extract audio, run ASR. Emits JSON to stdout.",
)


@app.command()
def main(
    url: Annotated[str, typer.Option(help="Short-video URL to ingest.")],
    platform: Annotated[
        str | None, typer.Option(help="Force platform; auto-detect if omitted.")
    ] = None,
    work_dir: Annotated[str | None, typer.Option(help="Override work directory.")] = None,
    no_asr: Annotated[bool, typer.Option(help="Skip ASR step (debug only).")] = False,
) -> None:
    """Ingest a URL and emit structured JSON to stdout."""
    cfg = load_config()
    configure_logging(log_level=cfg.log_level, log_dir=cfg.log_dir)
    log = structlog.get_logger("cli.ingest")

    try:
        wd = Path(work_dir) if work_dir else None
        result = asyncio.run(ingest_url(url, config=cfg, work_dir=wd, no_asr=no_asr))
        print(json.dumps(result, ensure_ascii=False))
    except ConnectedShortsError as exc:
        log.error("ingest.failed", code=exc.info.code, message=exc.info.message)
        error_payload = {
            "ok": False,
            "error": exc.to_dict(),
        }
        print(json.dumps(error_payload, ensure_ascii=False), file=sys.stderr)
        raise typer.Exit(code=1) from exc
    except Exception as exc:
        log.exception("ingest.unexpected_error")
        error_payload = {
            "ok": False,
            "error": {"code": "UNEXPECTED", "message": str(exc), "context": {}},
        }
        print(json.dumps(error_payload, ensure_ascii=False), file=sys.stderr)
        raise typer.Exit(code=2) from exc


if __name__ == "__main__":
    app()
