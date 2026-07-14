"""Token counting utilities.

Uses ``tiktoken`` for exact OpenAI counts and a robust heuristic fallback for
providers without a public local tokenizer (Anthropic, Gemini).
"""

from __future__ import annotations

import functools

try:
    import tiktoken
except ImportError:  # pragma: no cover - tiktoken is a hard dependency
    tiktoken = None  # type: ignore[assignment]

# Rough characters-per-token ratio used when no exact tokenizer is available.
_HEURISTIC_CHARS_PER_TOKEN = 4


@functools.lru_cache(maxsize=16)
def _encoding_for(model: str):
    if tiktoken is None:
        return None
    try:
        return tiktoken.encoding_for_model(model)
    except KeyError:
        return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str, model: str = "gpt-4o") -> int:
    """Return the token count for ``text`` under ``model``.

    Falls back to a character-based heuristic when an exact encoder is missing.
    """

    if not text:
        return 0
    enc = _encoding_for(model)
    if enc is not None:
        return len(enc.encode(text))
    return max(1, len(text) // _HEURISTIC_CHARS_PER_TOKEN)


def count_message_tokens(messages: list[dict[str, str]], model: str = "gpt-4o") -> int:
    """Estimate tokens for a list of ``{"role", "content"}`` messages.

    Adds a small per-message overhead to approximate chat formatting tokens.
    """

    total = 0
    for message in messages:
        total += count_tokens(message.get("content", ""), model)
        total += 4  # per-message framing overhead
    return total + 2  # priming
