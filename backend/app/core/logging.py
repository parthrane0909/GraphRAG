"""Structured logging with secret sanitization."""

from __future__ import annotations

import logging
import re
import sys


def _redact_kv(m: re.Match[str]) -> str:
    return f"{m.group(1)}{m.group(2)}***REDACTED***"


def _redact_bearer(m: re.Match[str]) -> str:
    return f"{m.group(1)}***REDACTED***"


def _redact_bolt(m: re.Match[str]) -> str:
    return f"{m.group(1)}***REDACTED***{m.group(3)}"


_SECRET_PATTERNS = [
    (re.compile(r"(?i)(api[_-]?key|token|password|secret|authorization)(\s*[=:]\s*)(\S+)"), _redact_kv),
    (re.compile(r"(?i)(bearer\s+)(\S+)"), _redact_bearer),
    (re.compile(r"(?i)(bolt://[^:/@\s]+:)([^@\s]+)(@)"), _redact_bolt),
    (re.compile(r"sk-[A-Za-z0-9_\-]{8,}"), lambda m: "***REDACTED***"),
]


def sanitize(message: str) -> str:
    """Redact likely secrets from a log message."""
    for pat, repl in _SECRET_PATTERNS:
        message = pat.sub(repl, message)
    return message


class _SanitizingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = sanitize(str(record.msg))
        if record.args:
            record.args = tuple(sanitize(str(a)) for a in record.args) if isinstance(record.args, tuple) else record.args
        return True


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)-7s %(name)s :: %(message)s")
    )
    handler.addFilter(_SanitizingFilter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
