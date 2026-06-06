"""Structured logging setup with key/token redaction.

Layer: shared  |  Exports: configure_logging.
Writes JSON to stderr (and optionally a rotating log file);
stdout is reserved for host Agent protocol output.
"""

from __future__ import annotations

import logging
import logging.handlers
import secrets
import sys
from collections.abc import MutableMapping
from pathlib import Path
from typing import Any, NamedTuple

import structlog


class LoggingInfo(NamedTuple):
    """Info returned by configure_logging for CLI to surface to user."""

    log_file: Path | None
    session_id: str


def _redact_key(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    """structlog processor: mask values for keys ending in _key or _token."""
    for key in list(event_dict):
        if isinstance(key, str) and (key.endswith("_key") or key.endswith("_token")):
            val = event_dict[key]
            if isinstance(val, str) and len(val) > 8:  # noqa: PLR2004
                event_dict[key] = val[:3] + "***" + val[-4:]
            else:
                event_dict[key] = "***"
    return event_dict


def _make_session_processor(session_id: str) -> Any:
    """Build a structlog processor that injects session_id into every event."""

    def _add_session(
        _logger: Any,
        _method_name: str,
        event_dict: MutableMapping[str, Any],
    ) -> MutableMapping[str, Any]:
        event_dict.setdefault("session_id", session_id)
        return event_dict

    return _add_session


def configure_logging(log_level: str = "INFO", log_dir: Path | None = None) -> LoggingInfo:
    """Configure structlog and stdlib logging for the skill.

    Logs go to stderr as JSON lines.  If *log_dir* is given they also go to
    a rotating JSON file (``connected-shorts.log``) under that directory.

    Every event is tagged with a per-process ``session_id`` (6-char hex) so
    a single CLI invocation can be grep'd out of a shared log file.

    Returns:
        LoggingInfo(log_file, session_id).
    """
    session_id = secrets.token_hex(3)  # 6 hex chars, ~16M values, collision-safe per-day

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            _make_session_processor(session_id),
            _redact_key,
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    level = getattr(logging, log_level.upper(), logging.INFO)
    fmt = logging.Formatter("%(message)s")

    root = logging.getLogger()
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(fmt)
    root.addHandler(handler)

    log_file: Path | None = None
    if log_dir is not None:
        log_dir = log_dir.expanduser().resolve()
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "connected-shorts.log"
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)

    root.setLevel(level)
    return LoggingInfo(log_file=log_file, session_id=session_id)
