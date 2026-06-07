"""CLI entry: rebuild the JSONL index by scanning the vault.

Stub for Phase 2.
"""

from __future__ import annotations

import json
import sys

import typer

app = typer.Typer(
    add_completion=False, help="Rebuild the connected-shorts index from vault contents."
)


@app.command()
def main() -> None:
    """Not yet implemented — see docs/roadmap.md Phase 2."""
    error = {
        "ok": False,
        "error": {"code": "NOT_IMPLEMENTED", "message": "`cshorts reindex` is a Phase 2 feature."},
    }
    print(json.dumps(error, ensure_ascii=False))
    sys.exit(2)


if __name__ == "__main__":
    app()
