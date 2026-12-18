"""Retail flip scoring — same mechanism as PocketProRE, retail domain.

Deo (2026-12-18): same mechanisms, two different projects. DeoShop is
retail online products; PocketProRE is real estate. Both use: purchase
price -> find buyers who pay more -> keep the difference, probability
scoring, and a trend purchaser profile as metadata sales profile.

Here the purchase price is the item buy-in, previous purchases/sales
are the recorded sold-listing comps, and the regional/trend profile is
built per category + location from those recorded sales. Nothing is
invented: no comps means a thin-evidence score that says so.
"""

from __future__ import annotations

import statistics
from collections import Counter


def _comps(items: list[dict]) -> list[dict]:
    out = []
    for item in items:
        for comp in item.get("comps") or []:
            if comp.get("sold_price") is not None:
                out.append({**comp, "_category": item.get("category", ""),
                            "_location": item.get("location", "")})
    return out


def sales_profile(item: dict, all_items: list[dict]) -> dict:
    """Typical-buyer metadata from previous recorded sales.

    Prefers sales in the same category; falls back to all recorded
    sales and labels the scope honestly.
    """
    comps = _comps(all_items)
    same = [c for c in comps if c["_category"] and c["_category"] == item.get("category")]
    pool, scope = (same, "category") if same else (comps, "all recorded sales")
    if not pool:
        return {
            "scope": "none",
            "category": item.get("category", ""),
            "location": item.get("location", ""),
            "recorded_sales": 0,
            "typical_sold_price": None,
            "band_low": None,
            "band_high": None,
            "trend_pct": None,
            "best_source": None,
            "label": "No recorded sales yet — add sold comps to build the buyer profile.",
        }
    prices = sorted(float(c["sold_price"]) for c in pool)
    dated = sorted([c for c in pool if c.get("date")], key=lambda c: c["date"])
    trend = None
    if len(dated) >= 2:
        half = len(dated) // 2
        early = statistics.mean(float(c["sold_price"]) for c in dated[:half] or dated[:1])
        late = statistics.mean(float(c["sold_price"]) for c in dated[half:])
        if early:
            trend = round((late - early) / early, 4)
    sources = Counter(c.get("source") for c in pool if c.get("source"))
    typical = round(statistics.median(prices), 2)
    return {
        "scope": scope,
        "category": item.get("category", ""),
        "location": item.get("location", ""),
        "recorded_sales": len(pool),
        "typical_sold_price": typical,
        "band_low": prices[len(prices) // 4],
        "band_high": prices[(3 * len(prices)) // 4] if len(prices) > 1 else prices[0],
        "trend_pct": trend,
        "best_source": sources.most_common(1)[0][0] if sources else None,
        "label": (
            f"Typical buyer here pays about ${typical:,.2f} "
            f"({len(pool)} recorded sale{'s' if len(pool) != 1 else ''}, {scope})."
        ),
    }


def break_even_buyer_price(item: dict, fee_rate: float) -> float:
    """Lowest buyer price that covers purchase price + fees."""
    buy_in = float(item.get("buy_in") or 0)
    if fee_rate >= 1:
        return buy_in
    return round(buy_in / (1 - fee_rate), 2)


def probability_of_sale(item: dict, profile: dict, buyer_count: int,
                        search_count: int) -> dict:
    """Probability rating from previous-sale trends + buyer demand.

    Weights: recorded-sale evidence 35, price fit vs typical buyer
    price 30, buyer demand on file 20, profit gate 15.
    """
    indicators = []
    comps = item.get("comps") or []
    evidence = min(len(comps), 4) / 4 * 35
    indicators.append(
        f"{len(comps)} recorded sale{'s' if len(comps) != 1 else ''} for this product"
        if comps else "No recorded sales yet — thin evidence"
    )

    sale = item.get("effective_price") or item.get("sale_price")
    typical = profile.get("typical_sold_price")
    if sale is None:
        fit = 0
        indicators.append("No sale price yet — add a requested price or sold comps")
    elif typical is None:
        fit = 12
        indicators.append("Priced, but no typical buyer price to compare yet")
    elif sale <= typical:
        fit = 30
        indicators.append("Priced at or under what buyers usually pay")
    else:
        over = (sale - typical) / typical if typical else 1
        fit = max(0, 30 * (1 - over))
        indicators.append("Priced over what buyers usually pay — harder to sell")

    demand_n = buyer_count + search_count
    demand = min(demand_n, 3) / 3 * 20 if demand_n else 4
    indicators.append(
        f"{buyer_count} buyer{'s' if buyer_count != 1 else ''} on file, "
        f"{search_count} buyer search{'es' if search_count != 1 else ''} recorded"
    )

    gate = item.get("gate")
    gate_pts = {"free": 15, "consider": 13, "review": 7,
                "needs free or higher profit": 6, "needs pricing": 0}.get(gate, 5)
    indicators.append(f"Money-out gate: {gate}")

    pct = round(max(5, min(95, evidence + fit + demand + gate_pts)))
    rating = ("Strong chance" if pct >= 75 else "Good chance" if pct >= 55
              else "Fair chance" if pct >= 35 else "Weak chance")
    profit = item.get("profit")
    return {
        "probability_pct": pct,
        "rating": rating,
        "likely_profit": round(profit * pct / 100, 2) if profit is not None else None,
        "indicators": indicators,
    }


def enrich_scored(item: dict, all_items: list[dict], buyers: list[dict],
                  searches: list[dict], fee_rate: float) -> dict:
    out = dict(item)
    profile = sales_profile(item, all_items)
    item_buyers = [b for b in buyers if b.get("item_id") == item.get("id")]
    item_searches = [s for s in searches if s.get("item_id") == item.get("id")]
    out["purchase_price"] = float(item.get("buy_in") or 0)
    out["break_even_buyer_price"] = break_even_buyer_price(item, fee_rate)
    out["sales_profile"] = profile
    out.update(probability_of_sale(item, profile, len(item_buyers), len(item_searches)))
    return out


def match_buyers(item: dict, buyers: list[dict], profile: dict,
                 fee_rate: float) -> list[dict]:
    """Rank recorded buyers by spread: who pays more, you keep the rest."""
    break_even = break_even_buyer_price(item, fee_rate)
    sale = item.get("effective_price") or item.get("sale_price")
    ranked = []
    for buyer in buyers:
        top = buyer.get("max_price")
        keep = (round(float(top) - float(item.get("buy_in") or 0)
                      - float(top) * fee_rate, 2) if top is not None else None)
        # Buyer probability: budget headroom 40, wants match 35, profile fit 25.
        if top is None or sale is None:
            budget = 15
        elif float(top) >= sale:
            budget = 40
        else:
            budget = max(0, 40 * float(top) / sale) if sale else 0
        wants = [str(w).lower() for w in (buyer.get("wants") or [])]
        category = str(item.get("category") or "").lower()
        wants_pts = 35 if category and category in wants else (18 if not wants else 8)
        loc = str(buyer.get("location") or "").lower()
        item_loc = str(item.get("location") or "").lower()
        profile_pts = 25 if loc and item_loc and (loc in item_loc or item_loc in loc) \
            else (15 if not loc else 8)
        pct = round(max(5, min(95, budget + wants_pts + profile_pts)))
        ranked.append({
            **buyer,
            "spread_if_top_price": keep,
            "pays_more": bool(top is not None and float(top) > break_even),
            "probability_pct": pct,
            "rating": ("Strong chance" if pct >= 75 else "Good chance" if pct >= 55
                       else "Fair chance" if pct >= 35 else "Weak chance"),
            "match_label": (
                "Pays more — you keep the difference" if top is not None and float(top) > break_even
                else "Below break-even — you would not keep a profit"
                if top is not None else "No top price recorded yet"
            ),
        })
    ranked.sort(key=lambda b: -(b["spread_if_top_price"]
                                if b["spread_if_top_price"] is not None else float("-inf")))
    return ranked
