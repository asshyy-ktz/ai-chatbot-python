"""Unit tests for token counting."""

from __future__ import annotations

from src.utils.token_counter import count_message_tokens, count_tokens


def test_count_tokens_empty_is_zero():
    assert count_tokens("") == 0


def test_count_tokens_positive():
    assert count_tokens("Hello, world!") > 0


def test_count_tokens_scales_with_length():
    short = count_tokens("hi", model="unknown-model")
    long = count_tokens("hi " * 200, model="unknown-model")
    assert long > short


def test_count_message_tokens_includes_overhead():
    messages = [{"role": "user", "content": "hello"}]
    assert count_message_tokens(messages) >= count_tokens("hello")
