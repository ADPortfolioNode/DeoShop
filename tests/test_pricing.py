"""Pricing rule tests — Deo's rule: sale price is just below what the
market will bear, or the requested price, whichever is HIGHER, then
negotiated. Profit priority. Market ceiling comes from sold listings.
"""

import pytest

from backend import pricing


def test_just_below_is_one_percent_at_least_one_dollar():
    assert pricing.just_below(500) == 495.00
    assert pricing.just_below(150) == 148.50
    assert pricing.just_below(50) == 49.00
    assert pricing.just_below(20) == 19.00


def test_sale_price_takes_market_just_below_when_it_is_higher():
    # Market $500 -> just below $495; requested $45 -> sale $495.
    assert pricing.sale_price(45, 500) == 495.00


def test_sale_price_takes_requested_when_it_is_higher():
    # Market $100 -> just below $99; requested $120 -> sale $120.
    assert pricing.sale_price(120, 100) == 120.00


def test_sale_price_with_no_comps_uses_requested():
    assert pricing.sale_price(80, None) == 80.00


def test_sale_price_with_no_requested_uses_just_below_market():
    assert pricing.sale_price(None, 200) == 198.00


def test_sale_price_with_neither_is_none():
    assert pricing.sale_price(None, None) is None


def test_profit_subtracts_buy_in_and_fees():
    # $495 sale, $0 in, 10% fees ($49.50) -> $445.50 profit.
    assert pricing.profit(495, 0, 0.10) == 445.50
    # $148.50 sale, $40 in, 10% fees ($14.85) -> $93.65 profit.
    assert pricing.profit(148.50, 40, 0.10) == 93.65


def test_free_item_roi_is_none_and_labelled_free():
    assert pricing.roi(445.50, 0) is None
    assert pricing.roi_label(0) == "free"
    assert pricing.roi(93.65, 40) == pytest.approx(2.3412, abs=0.001)
    assert pricing.roi_label(40) == "paid"


def test_gate_free_is_always_optimum():
    assert pricing.gate_status(0, 10) == "free"
    assert pricing.gate_status(0, None) == "free"


def test_gate_sub_100_buy_in_needs_profit_over_1000():
    # $90 in, $1,150 profit -> consider.
    assert pricing.gate_status(90, 1150) == "consider"
    # $90 in, $1,000 profit exactly -> NOT over $1,000 -> needs free.
    assert pricing.gate_status(90, 1000) == "needs free or higher profit"
    # $40 in, $93.65 profit -> needs free or higher profit.
    assert pricing.gate_status(40, 93.65) == "needs free or higher profit"


def test_gate_buy_in_100_or_more_is_review():
    assert pricing.gate_status(100, 5000) == "review"
    assert pricing.gate_status(250, 50) == "review"


def test_gate_no_profit_figure_needs_pricing():
    assert pricing.gate_status(50, None) == "needs pricing"


def test_negotiated_price_never_rewrites_sale_price():
    item = {"negotiated_price": 400}
    # Effective price is the negotiation; the computed sale price stays.
    assert pricing.effective_price(item, 495.00) == 400.00
    assert pricing.sale_price(45, 500) == 495.00
    assert pricing.effective_price({"negotiated_price": None}, 495.00) == 495.00
