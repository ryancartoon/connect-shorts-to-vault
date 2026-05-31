"""Structured logging setup with key/token redaction.

Layer: shared  |  Exports: configure_logging.
Writes JSON to stderr (and optionally a rotating log file);
stdout is reserved for OpenClaw protocol output.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

import structlog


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


def configure_logging(log_level: str = "INFO", log_dir: Path | None = None) -> None:
    """Configure structlog and stdlib logging for the skill.

    Logs go to stderr as JSON lines.  If *log_dir* is given they also go to
    a rotating JSON file (``connected-shorts.log``) under that directory.
    """
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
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

    if log_dir is not None:
        log_dir = log_dir.expanduser().resolve()
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            log_dir / "connected-shorts.log",
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)

    root.setLevel(level)
