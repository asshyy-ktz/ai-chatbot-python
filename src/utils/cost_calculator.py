"""Per-provider cost estimation based on published token pricing.

Prices are USD per 1,000,000 tokens and can be tuned without code changes.
Unknown models fall back to a conservative default so cost is never zero.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPrice:
    input_per_mtok: float
    output_per_mtok: float


# USD per 1M tokens. Values are representative list prices.
_PRICING: dict[str, ModelPrice] = {
    # OpenAI
    "gpt-4o": ModelPrice(2.50, 10.00),
    "gpt-4o-mini": ModelPrice(0.15, 0.60),
    # Anthropic
    "claude-sonnet-4-20250514": ModelPrice(3.00, 15.00),
    "claude-3-5-haiku-20241022": ModelPrice(0.80, 4.00),
    # Google
    "gemini-2.5-flash": ModelPrice(0.30, 2.50),
    "gemini-2.5-pro": ModelPrice(1.25, 10.00),
}

_DEFAULT_PRICE = ModelPrice(1.00, 3.00)


def price_for(model: str) -> ModelPrice:
    return _PRICING.get(model, _DEFAULT_PRICE)


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Return the estimated USD cost for a completion, rounded to 6 dp."""

    price = price_for(model)
    cost = (
        prompt_tokens / 1_000_000 * price.input_per_mtok
        + completion_tokens / 1_000_000 * price.output_per_mtok
    )
    return round(cost, 6)
