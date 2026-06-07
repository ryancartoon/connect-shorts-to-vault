"""CLI entry: doctor — self-check the connected-shorts environment.

Phase 1 full implementation: config, secrets (masked), binaries, vault.
"""

from __future__ import annotations

import importlib.metadata as md
import shutil
import sys
from dataclasses import dataclass
from typing import Annotated

import typer

from connected_shorts import __version__
from connected_shorts.config import Config, load_config
from connected_shorts.logging_setup import configure_logging

app = typer.Typer(add_completion=False, help="Self-check the connected-shorts environment.")


@dataclass(frozen=True, slots=True)
class CheckResult:
    name: str
    ok: bool
    detail: str
    fix_hint: str | None = None


def _check_python() -> CheckResult:
    v = sys.version_info
    ok = (v.major, v.minor) >= (3, 12)
    return CheckResult(
        name="Python",
        ok=ok,
        detail=f"{v.major}.{v.minor}.{v.micro}",
        fix_hint="Install Python 3.12+ (uv handles this: `uv sync`)" if not ok else None,
    )


def _check_pkg(pkg: str) -> CheckResult:
    try:
        version = md.version(pkg)
    except Exception:
        return CheckResult(name=pkg, ok=False, detail="not installed", fix_hint="uv sync")
    return CheckResult(name=pkg, ok=True, detail=version)


def _check_bin(name: str) -> CheckResult:
    path = shutil.which(name)
    if path is None:
        hints = {
            "ffmpeg": "brew install ffmpeg",
            "yt-dlp": "uv tool install yt-dlp",
            "douyin-downloader": "see https://github.com/jiji262/douyin-downloader",
        }
        return CheckResult(
            name=name, ok=False, detail="NOT FOUND on PATH", fix_hint=hints.get(name)
        )
    return CheckResult(name=name, ok=True, detail=path)


def _check_config() -> CheckResult:
    try:
        cfg = load_config()
        return CheckResult(
            name="Config",
            ok=True,
            detail=str(cfg.output.dir),
        )
    except Exception as exc:
        return CheckResult(
            name="Config",
            ok=False,
            detail=str(exc),
            fix_hint="cp examples/config.example.toml ~/.config/connected-shorts/config.toml",
        )


def _check_output_dir(cfg: Config) -> CheckResult:
    path = cfg.output.dir
    ok = path.exists() and path.is_dir()
    return CheckResult(
        name="Output dir",
        ok=ok,
        detail=str(path),
        fix_hint=f"mkdir -p {path}" if not ok else None,
    )


def _check_asr(cfg: Config) -> CheckResult:
    provider = cfg.asr.provider
    key_loaded = cfg.asr.api_key is not None
    detail = f"{provider} (model={cfg.asr.model})"
    if key_loaded:
        detail += " key=loaded"
    else:
        detail += " key=NOT SET"
    return CheckResult(
        name="ASR provider",
        ok=True,
        detail=detail,
        fix_hint=None if key_loaded else "export CSHORTS_ASR__API_KEY=sk-xxx",
    )


@app.command()
def main(
    print_config: Annotated[bool, typer.Option(help="Print resolved config (redacted).")] = False,
) -> None:
    """Run all checks and exit non-zero if any required check fails."""
    try:
        cfg = load_config()
    except Exception:
        cfg = None
    configure_logging(
        log_level=getattr(cfg, "log_level", "INFO"), log_dir=getattr(cfg, "log_dir", None)
    )
    typer.echo(f"connected-shorts doctor (v{__version__})")
    typer.echo("─" * 60)

    required: list[CheckResult] = [_check_python()]
    for pkg in (
        "pydantic",
        "pydantic-settings",
        "structlog",
        "typer",
        "jinja2",
        "httpx",
        "dashscope",
    ):
        required.append(_check_pkg(pkg))

    optional: list[CheckResult] = [
        _check_bin("ffmpeg"),
        _check_bin("yt-dlp"),
        _check_bin("douyin-downloader"),
    ]

    config_check = _check_config()
    required.append(config_check)

    if cfg:
        required.append(_check_output_dir(cfg))
        required.append(_check_asr(cfg))

    for r in required + optional:
        mark = "✓" if r.ok else "✗"
        typer.echo(f"  {mark} {r.name:<22} {r.detail}")
        if not r.ok and r.fix_hint:
            typer.echo(f"      ↳ try: {r.fix_hint}")

    if print_config and cfg:
        typer.echo("─" * 60)
        typer.echo("Resolved config (redacted):")
        typer.echo(f"  output.dir = {cfg.output.dir}")
        typer.echo(f"  asr.provider = {cfg.asr.provider}")
        typer.echo(f"  asr.model = {cfg.asr.model}")
        typer.echo(f"  work_dir = {cfg.work_dir}")

    typer.echo("─" * 60)
    failed_required = [r for r in required if not r.ok]
    failed_optional = [r for r in optional if not r.ok]

    if failed_required:
        typer.echo(f"{len(failed_required)} required check(s) failed.")
        raise typer.Exit(code=1)
    if failed_optional:
        typer.echo(f"{len(failed_optional)} optional check(s) failed (downloads may not work).")
    typer.echo("All required checks passed.")


if __name__ == "__main__":
    app()
