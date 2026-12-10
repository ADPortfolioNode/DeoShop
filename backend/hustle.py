"""Hustle Concierge ranking — pure logic over priced items.

Rank order: free items first (buy-in 0 — free-to-sale is optimum), then
by profit, highest first. The money-out gate rides along on every row so
the list never quietly recommends spending Deo's money.
"""

from __future__ import annotations

from . import pricing


def rank_items(priced_items: list[dict]) -> list[dict]:
    """priced_items are dicts already carrying sale_price, profit, roi and
    gate status (see store.enrich). Free first, then profit descending.
    Items with no profit figure sort last inside their group."""

    def sort_key(item):
        free = 0 if float(item.get("buy_in") or 0) == 0 else 1
        profit = item.get("profit")
        profit_key = -(profit if profit is not None else float("-inf"))
        return (free, profit_key)

    return sorted(priced_items, key=sort_key)


def possible_sales(item: dict) -> list[dict]:
    """Possible sales for one item, computed ONLY from its recorded sold-
    listing comps. No comps -> no sales listed, never invented ones.

    Each comp becomes one possible sale: the source it sold on, the sold
    price as evidence, the suggested price (just below that comp, per
    Deo's rule), and the date. Highest suggested price first.
    """
    sales = []
    for comp in item.get("comps") or []:
        sold = float(comp.get("sold_price"))
        sales.append(
            {
                "source": comp.get("source"),
                "evidence_sold_price": sold,
                "evidence_date": comp.get("date"),
                "suggested_price": pricing.just_below(sold),
                "note": "Sold here before — suggested just below that sold price.",
            }
        )
    sales.sort(key=lambda s: -s["suggested_price"])
    return sales


def sales_summary(item: dict) -> dict:
    sales = possible_sales(item)
    if not sales:
        return {"count": 0, "best_suggested_price": None, "best_source": None}
    best = sales[0]
    return {
        "count": len(sales),
        "best_suggested_price": best["suggested_price"],
        "best_source": best["source"],
    }
