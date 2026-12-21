"""Scrub tokens, secrets, Authorization headers, and query strings from logs."""

from __future__ import annotations

import logging
import re

BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/=-]+", re.IGNORECASE)
QUERY_TOKEN_RE = re.compile(r"([?&](?:token|ticket|secret|key|password)=)[^&\s\"']+", re.IGNORECASE)
AUTH_HEADER_RE = re.compile(r"((?:authorization|x-agent-secret)\s*[:=]\s*)[^\s,;\"']+", re.I)


def scrub_log_text(text: str) -> str:
    cleaned = BEARER_RE.sub(r"\1[REDACTED]", text)
    cleaned = QUERY_TOKEN_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = AUTH_HEADER_RE.sub(r"\1[REDACTED]", cleaned)
    return cleaned


class ScrubbingLogFilter(logging.Filter):
    """Logging filter that strips secrets/tokens/query params from every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = scrub_log_text(record.msg)
        if record.args:
            record.args = tuple(
                scrub_log_text(a) if isinstance(a, str) else a for a in record.args
            )
        return True
