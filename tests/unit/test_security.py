"""Unit tests for API-key hashing."""

from __future__ import annotations

from src.core.security import generate_api_key, hash_api_key, verify_api_key


def test_generated_keys_are_unique():
    assert generate_api_key() != generate_api_key()


def test_hash_is_deterministic():
    key = generate_api_key()
    assert hash_api_key(key) == hash_api_key(key)


def test_verify_matches_and_rejects():
    key = generate_api_key()
    stored = hash_api_key(key)
    assert verify_api_key(key, stored) is True
    assert verify_api_key("wrong-key", stored) is False
