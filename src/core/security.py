"""Security primitives: API-key hashing and generation."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from src.core.config import settings

_API_KEY_PREFIX = "sk_chatbot_"


def generate_api_key() -> str:
    """Generate a new opaque API key (shown to the user exactly once)."""

    return f"{_API_KEY_PREFIX}{secrets.token_urlsafe(32)}"


def hash_api_key(raw_key: str) -> str:
    """Deterministically hash an API key for at-rest storage.

    Uses HMAC-SHA256 keyed with ``SECRET_KEY`` so stored hashes are useless to
    an attacker who only reads the database.
    """

    return hmac.new(
        settings.secret_key.encode("utf-8"),
        raw_key.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_api_key(raw_key: str, stored_hash: str) -> bool:
    """Constant-time comparison of a presented key against its stored hash."""

    return hmac.compare_digest(hash_api_key(raw_key), stored_hash)
