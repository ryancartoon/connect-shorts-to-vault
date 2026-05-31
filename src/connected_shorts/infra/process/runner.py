"""Async subprocess runner with timeout and streaming.

Layer: infra  |  Exports: run_command.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from connected_shorts.errors import DownloaderError


async def run_command(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    timeout_seconds: float = 120.0,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run an external command asynchronously.

    Args:
        cmd: Command and arguments.
        cwd: Working directory.
        timeout_seconds: Seconds before SIGKILL.
        env: Optional environment overrides.

    Returns:
        dict with keys: returncode (int), stdout (str), stderr (str).

    Raises:
        DownloaderError on timeout or non-zero exit.
    """
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        stdout_data, stderr_data = await asyncio.wait_for(
            proc.communicate(), timeout=timeout_seconds
        )
    except TimeoutError as exc:
        raise DownloaderError(
            code="TIMEOUT",
            message=f"Command timed out after {timeout_seconds}s: {' '.join(cmd)}",
            context={"cmd": cmd, "timeout": timeout_seconds},
        ) from exc

    stdout = stdout_data.decode("utf-8", errors="replace")
    stderr = stderr_data.decode("utf-8", errors="replace")

    if proc.returncode != 0:
        raise DownloaderError(
            code="SUBPROCESS_ERROR",
            message=f"Command failed with exit code {proc.returncode}: {' '.join(cmd)}",
            context={
                "cmd": cmd,
                "returncode": proc.returncode,
                "stdout": stdout[:2000],
                "stderr": stderr[:2000],
            },
        )

    return {
        "returncode": proc.returncode,
        "stdout": stdout,
        "stderr": stderr,
    }
