"""macOS Keychain wrapper for secret retrieval.

Layer: infra  |  Exports: get_password.
Uses stdlib subprocess to call `security` CLI; zero extra dependencies.
"""

from __future__ import annotations

import subprocess

from connected_shorts.errors import SecretsError


def get_password(service: str, account: str) -> str | None:
    """Read a generic password from macOS Keychain.

    Returns None if the item does not exist.
    Raises SecretsError on unexpected security(1) failures.
    """
    cmd = [
        "security",
        "find-generic-password",
        "-s",
        service,
        "-a",
        account,
        "-w",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603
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
