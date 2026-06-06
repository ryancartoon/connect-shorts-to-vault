"""Secret resolution chain: env -> cmd -> keychain -> file.

Layer: infra  |  Exports: resolve_secret.
Each secret is resolved independently so that tests can inject fakes.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from connected_shorts.errors import SecretsError
from connected_shorts.infra.secrets.keychain import get_password


class SecretResolver:
    """Ordered resolution chain for a single secret key."""

    def __init__(self, key: str) -> None:
        self._key = key

    def resolve(self) -> str:
        """Return the secret value or raise SecretsError."""
        # 1. Direct environment variable
        val = os.environ.get(self._key)
        if val:
            return val

        # 2. _CMD environment variable (stdout of shell command)
        cmd_env = os.environ.get(f"{self._key}_CMD")
        if cmd_env:
            try:
                result = subprocess.run(  # noqa: S602
                    cmd_env,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    out = result.stdout.strip()
                    if out:
                        return out
            except subprocess.TimeoutExpired:
                raise SecretsError(
                    code="SECRET_CMD_TIMEOUT",
                    message=f"Secret command timed out: {self._key}_CMD",
                    context={"key": self._key, "command": cmd_env},
                ) from None
            except Exception as exc:
                raise SecretsError(
                    code="SECRET_CMD_FAILED",
                    message=f"Secret command failed: {self._key}_CMD",
                    context={"key": self._key, "command": cmd_env, "error": str(exc)},
                ) from None

        # 3. macOS Keychain (best-effort; skip on non-macOS silently)
        try:
            # Derive account name from key, e.g. CSHORTS_ASR__API_KEY -> asr
            account = self._derive_keychain_account()
            kc_val = get_password(service="connected-shorts", account=account)
            if kc_val:
                return kc_val
        except SecretsError:
            # Keychain error other than "not found" — propagate only if no fallback
            pass

        # 4. secrets.env file
        file_val = self._read_from_secrets_file()
        if file_val:
            return file_val

        raise SecretsError(
            code="MISSING_SECRET",
            message=f"Secret not found after exhausting resolution chain: {self._key}",
            context={"key": self._key},
        )

    def _derive_keychain_account(self) -> str:
        """Map env key name to Keychain account label.

        CSHORTS_ASR__API_KEY  -> "asr"  (simplistic; can be refined)
        """
        # Strip prefix and split by __
        bare = self._key.removeprefix("CSHORTS_")
        parts = bare.lower().split("__")
        if len(parts) >= 2:  # noqa: PLR2004
            return parts[0]
        return bare.lower()

    def _read_from_secrets_file(self) -> str | None:
        """Read a KEY=value line from secrets.env (project root or XDG config)."""
        xdg_home = os.environ.get("XDG_CONFIG_HOME")
        if xdg_home:
            xdg_path = Path(xdg_home) / "connected-shorts" / "secrets.env"
        else:
            xdg_path = Path.home() / ".config" / "connected-shorts" / "secrets.env"

        paths = [
            Path.cwd() / "secrets.env",
            xdg_path,
        ]
        for p in paths:
            if not p.exists():
                continue
            content = p.read_text(encoding="utf-8")
            for raw_line in content.splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, _, value = line.partition("=")
                if key.strip() == self._key and value.strip():
                    return value.strip().strip('"').strip("'")
        return None


def resolve_secret(key: str) -> str:
    """Shorthand: resolve a single secret by its env var name."""
    return SecretResolver(key).resolve()
