"""CLI entry: run end-to-end ingestion without LLM processing.

Contract: ingest → write-note in one step.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Annotated

import structlog
import typer

from connected_shorts.app.run_url import run_url
from connected_shorts.config import load_config
from connected_shorts.errors import ConnectedShortsError
from connected_shorts.logging_setup import configure_logging

app = typer.Typer(
    add_completion=False,
    help="End-to-end: download, ASR, write note. No LLM processing.",
)


@app.command()
def main(
    url: Annotated[str, typer.Option(help="Short-video URL to process.")],
    platform: Annotated[
        str | None, typer.Option(help="Force platform; auto-detect if omitted.")
    ] = None,
    work_dir: Annotated[str | None, typer.Option(help="Override work directory.")] = None,
    output_dir: Annotated[
        str | None, typer.Option("--output-dir", help="Override output directory.")
    ] = None,
    no_asr: Annotated[bool, typer.Option(help="Skip ASR step (debug only).")] = False,
) -> None:
    """Run end-to-end: ingest URL → write note with transcript as summary."""
    cfg = load_config()
    configure_logging(log_level=cfg.log_level, log_dir=cfg.log_dir)
    log = structlog.get_logger("cli.run")

    try:
        if output_dir:
            cfg.output.dir = Path(output_dir)
        wd = Path(work_dir) if work_dir else None

        result = asyncio.run(run_url(url, config=cfg, work_dir=wd, no_asr=no_asr))
        print(json.dumps(result, ensure_ascii=False))
    except ConnectedShortsError as exc:
        log.error("run.failed", code=exc.info.code, message=exc.info.message)
        error_payload = {
            "ok": False,
            "error": exc.to_dict(),
        }
        print(json.dumps(error_payload, ensure_ascii=False), file=sys.stderr)
        raise typer.Exit(code=1) from exc
    except Exception as exc:
        log.exception("run.unexpected_error")
        error_payload = {
            "ok": False,
            "error": {"code": "UNEXPECTED", "message": str(exc), "context": {}},
        }
        print(json.dumps(error_payload, ensure_ascii=False), file=sys.stderr)
        raise typer.Exit(code=2) from exc


if __name__ == "__main__":
    app()
