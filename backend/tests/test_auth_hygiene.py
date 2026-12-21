"""Tests for Phase 4: single-use WS tickets, rejecting ?token=, and log scrubbing."""

from __future__ import annotations

import logging

from app.log_scrubber import ScrubbingLogFilter, scrub_log_text
from app.ws_tickets import issue_ws_ticket, redeem_ws_ticket


class _FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def setex(self, key: str, _ttl: int, val: str) -> None:
        self.store[key] = val

    def getdel(self, key: str) -> str | None:
        return self.store.pop(key, None)


def test_ws_ticket_is_single_use_and_deployment_bound() -> None:
    fake = _FakeRedis()
    ticket = issue_ws_ticket("user-1", "dep-1", redis_client=fake)

    # Wrong deployment cannot redeem it
    assert redeem_ws_ticket(ticket, "dep-other", redis_client=fake) is None
    # Deleted on attempted use (single-use)
    assert redeem_ws_ticket(ticket, "dep-1", redis_client=fake) is None

    fresh = issue_ws_ticket("user-1", "dep-1", redis_client=fake)
    assert redeem_ws_ticket(fresh, "dep-1", redis_client=fake) == "user-1"
    # Cannot replay
    assert redeem_ws_ticket(fresh, "dep-1", redis_client=fake) is None


def test_scrub_log_text_strips_tokens_and_query_params() -> None:
    fake_jwt = "eyJhbGciOiJIUzI1NiJ9.FAKE_PAYLOAD.FAKE_SIG"
    raw = (
        f'GET /api/ws/deployments/1/logs?token={fake_jwt}&ticket=abc123 '
        f'Authorization: Bearer {fake_jwt} x-agent-secret=supersecret'
    )
    cleaned = scrub_log_text(raw)
    assert fake_jwt not in cleaned
    assert "abc123" not in cleaned
    assert "supersecret" not in cleaned
    assert "[REDACTED]" in cleaned

    filt = ScrubbingLogFilter()
    rec = logging.LogRecord("app", logging.INFO, "", 1, raw, (), None)
    assert filt.filter(rec) is True
    assert fake_jwt not in rec.msg
    assert "supersecret" not in rec.msg
