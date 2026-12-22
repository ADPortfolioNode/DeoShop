"""DeoShop pricing — pure functions.

Deo's pricing rule (2026-12-08): the sale price is just below what the
market will bear, or the requested price, whichever is HIGHER, then
negotiated. Profit priority.

- The market ceiling comes from SOLD listings (the item's recorded comps),
  never from asking prices.
- "Just below" means 1% under the market max, at least $1 under, rounded
  to cents. $500 market -> $495. $50 market -> $49.
- Negotiation is a manual step: a negotiated_price is recorded on the item
  and becomes the effective price, but it never rewrites the computed
  sale price.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(v) -> float:
    return float(Decimal(str(v)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def just_below(market_max: float) -> float:
    """One step under the market ceiling: 1% under, at least $1 under."""
    if market_max is None or market_max <= 0:
        raise ValueError("market_max must be a positive price")
    if market_max <= 1.0:
        return round(market_max * 0.99, 2)
    step = max(1.0, round(market_max * 0.01, 2))
    return round(market_max - step, 2)


def sale_price(requested_price, market_max) -> float | None:
    """Deo's rule: max(just below market max, requested price).

    - No comps yet (market_max None) -> the requested price is all we have.
    - No requested price -> just below the market max.
    - Neither -> None (the item has no price basis yet).
    """
    if market_max is None and requested_price is None:
        return None
    if market_max is None:
        return round(float(requested_price), 2)
    below = just_below(float(market_max))
    if requested_price is None:
        return below
    return round(max(below, float(requested_price)), 2)


def fees_for(effective_price: float, fee_rate: float) -> float:
    """Marketplace fees on the price the item actually sells for."""
    return round(float(effective_price) * float(fee_rate), 2)


def profit(effective_price, buy_in, fee_rate: float) -> float | None:
    """Profit = sale price - buy-in - fees. None when there is no price."""
    if effective_price is None:
        return None
    return round(float(effective_price) - float(buy_in) - fees_for(effective_price, fee_rate), 2)


def roi(profit_value, buy_in) -> float | None:
    """Return on investment. Free items (buy-in 0) have no ROI number —
    they are labelled "free" and ranked first, not divided by zero."""
    if profit_value is None:
        return None
    if float(buy_in) == 0:
        return None
    return round(float(profit_value) / float(buy_in), 4)


def roi_label(buy_in) -> str:
    return "free" if float(buy_in) == 0 else "paid"


def gate_status(buy_in, profit_value) -> str:
    """Deo's money-out gate.

    - buy-in 0 (free): "free" — optimum, always surfaced.
    - buy-in under $100 with profit over $1,000: "consider".
    - buy-in under $100 with profit $1,000 or less: "needs free or higher
      profit" — do not spend on it as it stands.
    - buy-in $100 or more: "review" — above the under-$100 investment
      rule; a human decides, the app does not bless it.
    - No profit figure yet: "needs pricing".
    """
    if float(buy_in) == 0:
        return "free"
    if profit_value is None:
        return "needs pricing"
    if float(buy_in) < 100:
        return "consider" if float(profit_value) > 1000 else "needs free or higher profit"
    return "review"


def keystone_display_price(cost) -> float | None:
    """Keystone display price = 2x item cost (Deo 2026-12-22)."""
    if cost is None or float(cost) <= 0:
        return None
    return _money(Decimal(str(cost)) * 2)


def profit_margin(retail_price, cost) -> float | None:
    """Margin from item COST, never from retail alone: retail - cost."""
    if retail_price is None or cost is None or float(cost) <= 0:
        return None
    return _money(Decimal(str(retail_price)) - Decimal(str(cost)))


WHOLESALE_NEGOTIATION_ROOM = 5.00


def wholesale_unit_price(cost) -> float | None:
    """Wholesale price (Deo 2026-12-22 correction): cost + $5
    negotiation room: negotiate from there, never break the cost
    floor. Cost is the Printful.com price; the
    StainlessDeoism sale price is keystoned. Supersedes the earlier
    bulk = cost + half-margin rule. Unknown cost -> None, never
    guessed from retail."""
    if cost is None or float(cost) <= 0:
        return None
    return _money(Decimal(str(cost)) + Decimal("5"))


def bulk_unit_price(retail_price, cost) -> float | None:
    """Compat alias: bulk/wholesale unit price = cost + $5
    negotiation room (retail no longer enters the formula)."""
    return wholesale_unit_price(cost)


def effective_price(item: dict, computed_sale_price) -> float | None:
    """The price profit is measured on: a recorded negotiation wins,
    otherwise the computed sale price. Negotiation never rewrites the
    computed sale price itself."""
    negotiated = item.get("negotiated_price")
    if negotiated is not None:
        return round(float(negotiated), 2)
    return computed_sale_price
