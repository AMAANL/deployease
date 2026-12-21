"""Short-lived, single-use, user- and deployment-bound WebSocket tickets (Redis-backed)."""

from __future__ import annotations

import json
import secrets

import redis

from app.config import REDIS_URL

TICKET_PREFIX = "deployease:ws_ticket:"
TICKET_TTL_SECONDS = 30


def _redis_client() -> redis.Redis:
    return redis.from_url(REDIS_URL, decode_responses=True)


def issue_ws_ticket(
    user_id: str,
    deployment_id: str,
    *,
    redis_client: redis.Redis | None = None,
    ttl_seconds: int = TICKET_TTL_SECONDS,
) -> str:
    ticket = secrets.token_urlsafe(32)
    client = redis_client or _redis_client()
    payload = json.dumps({"user_id": user_id, "deployment_id": deployment_id})
    client.setex(f"{TICKET_PREFIX}{ticket}", ttl_seconds, payload)
    return ticket


def redeem_ws_ticket(
    ticket: str,
    expected_deployment_id: str,
    *,
    redis_client: redis.Redis | None = None,
) -> str | None:
    """Atomically fetch and delete a ticket; returns user_id if valid, else None."""
    if not ticket or len(ticket) < 16:
        return None
    client = redis_client or _redis_client()
    key = f"{TICKET_PREFIX}{ticket}"
    raw = client.getdel(key)
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if data.get("deployment_id") != expected_deployment_id:
        return None
    return str(data.get("user_id") or "") or None
