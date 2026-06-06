"""macOS Keychain wrapper for secret retrieval.

Layer: infra  |  Exports: get_password.
Uses stdlib subprocess to call `security` CLI; zero extra dependencies.
"""

from __future__ import annotations

import subprocess
import sys

from connected_shorts.errors import SecretsError


def get_password(service: str, account: str) -> str | None:
    """Read a generic password from macOS Keychain.

    Returns None if the item does not exist, or if the platform is not macOS.
    Raises SecretsError on unexpected security(1) failures.
    """
    # Keychain is macOS-only; skip silently on other platforms.
    if sys.platform != "darwin":
        return None

    cmd = [  # type: ignore[unreachable]
        "security",
        "find-generic-password",
        "-s",
        service,
        "-a",
        account,
        "-w",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603
    except (FileNotFoundError, PermissionError):
        # `security` binary unavailable or not executable on this system.
        return None
    if proc.returncode == 0:
        return proc.stdout.strip()
    _err_item_not_found = 44  # errSecItemNotFound
    if (
        "The specified item could not be found in the keychain" in proc.stderr
        or proc.returncode == _err_item_not_found
    ):
        return None
    raise SecretsError(
        code="KEYCHAIN_ERROR",
        message="macOS Keychain lookup failed.",
        context={"service": service, "account": account, "stderr": proc.stderr.strip()},
    )
