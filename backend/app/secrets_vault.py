"""Fernet encryption, masking, and log redaction for project secrets."""

from __future__ import annotations

from collections.abc import Iterable

from cryptography.fernet import Fernet, InvalidToken

from app.config import ENCRYPTION_KEY

MASKED_VALUE = "••••••••"
REDACTED_MARKER = "[REDACTED]"

_ephemeral_fernet: Fernet | None = None


def _get_fernet() -> Fernet:
    global _ephemeral_fernet
    if ENCRYPTION_KEY:
        return Fernet(ENCRYPTION_KEY.encode("utf-8"))
    if _ephemeral_fernet is None:
        _ephemeral_fernet = Fernet(Fernet.generate_key())
    return _ephemeral_fernet


def encrypt_secret(plain_value: str) -> str:
    return _get_fernet().encrypt(plain_value.encode("utf-8")).decode("utf-8")


def decrypt_secret(token: str) -> str:
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Could not decrypt secret (check ENCRYPTION_KEY).") from exc


def mask_secret() -> str:
    return MASKED_VALUE


def redact_secrets(text: str, secret_values: Iterable[str]) -> str:
    """Replace any occurrence of known secret values in text with [REDACTED]."""
    result = text
    # Replace longest first so partial substrings don't leave fragments behind.
    ordered = sorted({v for v in secret_values if v and len(v) >= 4}, key=len, reverse=True)
    for secret in ordered:
        if secret in result:
            result = result.replace(secret, REDACTED_MARKER)
    return result
