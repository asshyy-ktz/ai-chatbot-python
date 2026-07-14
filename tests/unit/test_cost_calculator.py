"""Unit tests for cost estimation."""

from __future__ import annotations

from src.utils.cost_calculator import estimate_cost, price_for


def test_known_model_pricing():
    price = price_for("gpt-4o")
    assert price.input_per_mtok == 2.50
    assert price.output_per_mtok == 10.00


def test_unknown_model_uses_default():
    price = price_for("some-future-model")
    assert price.input_per_mtok > 0


def test_estimate_cost_zero_tokens():
    assert estimate_cost("gpt-4o", 0, 0) == 0.0


def test_estimate_cost_computes_expected():
    # 1M input @2.50 + 1M output @10.00 = 12.50
    assert estimate_cost("gpt-4o", 1_000_000, 1_000_000) == 12.5


def test_estimate_cost_is_rounded():
    cost = estimate_cost("gpt-4o", 3, 5)
    assert cost == round(cost, 6)
