"""DeoShop flip math — purchase price first, keep the difference.

Plain words, honest math. A flip starts with what you pay, adds every
cost of holding and selling, and the difference a buyer pays above
that all-in number is what you keep. Rentals run the same property
the other way: rent in, costs out, what is left each month and year.

Nothing here invents a price. Every number comes from the property
record Deo entered (or a SAMPLE-labelled seed) — the concierge only
does arithmetic on it.
"""

from __future__ import annotations


def _num(value, default=0.0) -> float:
    try:
        return float(value) if value is not None else default
    except (TypeError, ValueError):
        return default


def flip_math(prop: dict) -> dict:
    """All-in cost, difference kept, ROI and time to return for a flip."""
    purchase = _num(prop.get("purchase_price"))
    closing_buy = _num(prop.get("closing_costs_buy"))
    repairs = _num(prop.get("repairs"))
    carrying_monthly = _num(prop.get("carrying_monthly"))
    months = max(0.0, _num(prop.get("hold_months"), 6))
    carrying = carrying_monthly * months
    buyer_price = prop.get("target_buyer_price")
    buyer_price = _num(buyer_price) if buyer_price is not None else None
    sell_fee_rate = _num(prop.get("sell_fee_rate"), 0.06)

    cash_in = purchase + closing_buy + repairs + carrying
    sell_fees = round(buyer_price * sell_fee_rate, 2) if buyer_price else None
    all_in = round(cash_in + (sell_fees or 0), 2)
    difference_kept = (
        round(buyer_price - all_in, 2) if buyer_price is not None else None
    )
    roi = (
        round(difference_kept / cash_in, 4)
        if difference_kept is not None and cash_in > 0
        else None
    )
    # Annualised so a 3-month flip and a 12-month flip compare fairly.
    roi_annual = (
        round(roi * (12 / months), 4) if roi is not None and months > 0 else None
    )
    # The lowest buyer price that still keeps $0 — below this you lose.
    break_even = (
        round(cash_in / (1 - sell_fee_rate), 2) if sell_fee_rate < 1 else None
    )
    # Highest purchase price that still keeps the target profit.
    target_profit = _num(prop.get("target_profit"), 25000)
    max_purchase = None
    if buyer_price is not None:
        max_purchase = round(
            buyer_price - (sell_fees or 0) - closing_buy - repairs - carrying
            - target_profit,
            2,
        )
    verdict = "needs a buyer price"
    if difference_kept is not None:
        if difference_kept <= 0:
            verdict = "loses money at this buyer price"
        elif roi is not None and roi >= 0.20:
            verdict = "strong flip"
        elif roi is not None and roi >= 0.10:
            verdict = "workable flip"
        else:
            verdict = "thin flip — small cushion"
    return {
        "purchase_price": purchase,
        "closing_costs_buy": closing_buy,
        "repairs": repairs,
        "carrying_total": round(carrying, 2),
        "hold_months": months,
        "cash_in": round(cash_in, 2),
        "target_buyer_price": buyer_price,
        "sell_fees": sell_fees,
        "sell_fee_rate": sell_fee_rate,
        "all_in_cost": all_in,
        "difference_kept": difference_kept,
        "roi": roi,
        "roi_annualised": roi_annual,
        "months_to_return": months,
        "break_even_buyer_price": break_even,
        "target_profit": target_profit,
        "max_purchase_for_target": max_purchase,
        "verdict": verdict,
    }


def rental_math(prop: dict) -> dict:
    """Rent in, costs out: monthly cash left, yearly yield, cap rate."""
    purchase = _num(prop.get("purchase_price"))
    closing_buy = _num(prop.get("closing_costs_buy"))
    repairs = _num(prop.get("repairs"))
    rent = prop.get("monthly_rent")
    rent = _num(rent) if rent is not None else None
    expenses = _num(prop.get("monthly_expenses"))
    vacancy_rate = _num(prop.get("vacancy_rate"), 0.05)
    cash_in = purchase + closing_buy + repairs
    if rent is None:
        return {
            "monthly_rent": None,
            "monthly_expenses": expenses,
            "cash_left_monthly": None,
            "cash_left_yearly": None,
            "yield_on_cash_in": None,
            "cap_rate": None,
            "rent_to_price": None,
            "one_percent_rule": None,
            "verdict": "needs a rent number",
        }
    effective_rent = rent * (1 - vacancy_rate)
    cash_left = round(effective_rent - expenses, 2)
    yearly = round(cash_left * 12, 2)
    yield_on_cash = round(yearly / cash_in, 4) if cash_in > 0 else None
    cap = round((effective_rent * 12 - expenses * 12) / purchase, 4) if purchase else None
    rent_to_price = round(rent / purchase, 4) if purchase else None
    verdict = "loses money monthly" if cash_left <= 0 else (
        "strong rental" if (yield_on_cash or 0) >= 0.08 else "workable rental"
    )
    return {
        "monthly_rent": rent,
        "monthly_expenses": expenses,
        "vacancy_rate": vacancy_rate,
        "cash_left_monthly": cash_left,
        "cash_left_yearly": yearly,
        "yield_on_cash_in": yield_on_cash,
        "cap_rate": cap,
        "rent_to_price": rent_to_price,
        "one_percent_rule": bool(rent_to_price and rent_to_price >= 0.01),
        "verdict": verdict,
    }


def enrich_property(prop: dict) -> dict:
    out = dict(prop)
    out["flip"] = flip_math(prop)
    out["rental"] = rental_math(prop)
    # Concierge line: one plain sentence, profit angle always.
    f, r = out["flip"], out["rental"]
    if f["difference_kept"] is not None:
        out["concierge_line"] = (
            f"Pay ${f['purchase_price']:,.0f}, all-in ${f['all_in_cost']:,.0f}, "
            f"buyer at ${f['target_buyer_price']:,.0f} keeps "
            f"${f['difference_kept']:,.0f} in about {f['hold_months']:g} months."
        )
    elif r["cash_left_monthly"] is not None:
        out["concierge_line"] = (
            f"Rent leaves ${r['cash_left_monthly']:,.0f} a month after costs."
        )
    else:
        out["concierge_line"] = "Add a buyer price or a rent number to see the profit angle."
    return out


def match_buyers(prop: dict, buyers: list[dict]) -> list[dict]:
    """Buyers who will pay more: rank by spread over all-in cost.

    A buyer matches when their top price clears the break-even buyer
    price; the spread is what Deo keeps if that buyer pays their top.
    Buyers below break-even are listed last, honestly marked.
    """
    f = flip_math(prop)
    break_even = f["break_even_buyer_price"]
    area = (prop.get("area") or "").strip().lower()
    rows = []
    for b in buyers:
        top = b.get("max_price")
        top = _num(top) if top is not None else None
        areas = [a.strip().lower() for a in (b.get("areas") or [])]
        area_ok = not areas or not area or area in areas
        spread = None
        if top is not None:
            sell_fees = top * f["sell_fee_rate"]
            spread = round(top - sell_fees - f["cash_in"], 2)
        pays_more = bool(top is not None and break_even is not None and top >= break_even)
        rows.append({
            **b,
            "spread_if_top_price": spread,
            "pays_more_than_all_in": pays_more,
            "area_match": area_ok,
            "match_label": (
                "Pays more — you keep the difference" if pays_more and area_ok
                else "Pays enough, different area" if pays_more
                else "Below break-even — would lose money"
            ),
        })
    rows.sort(key=lambda r: (
        not r["pays_more_than_all_in"],
        not r["area_match"],
        -(r["spread_if_top_price"] if r["spread_if_top_price"] is not None else -1e18),
    ))
    return rows


def dashboard(properties: list[dict], buyers: list[dict]) -> dict:
    enriched = [enrich_property(p) for p in properties]
    flips = [p for p in enriched if p["flip"]["difference_kept"] is not None]
    rentals = [p for p in enriched if p["rental"]["cash_left_monthly"] is not None]
    ranked = sorted(
        enriched,
        key=lambda p: -(p["flip"]["difference_kept"] if p["flip"]["difference_kept"] is not None else -1e18),
    )
    return {
        "counts": {
            "properties": len(enriched),
            "flips_priced": len(flips),
            "rentals_priced": len(rentals),
            "buyers": len(buyers),
            "sample_properties": sum(1 for p in enriched if p.get("seed")),
        },
        "totals": {
            "cash_in_all": round(sum(p["flip"]["cash_in"] for p in enriched), 2),
            "difference_kept_all": round(sum(p["flip"]["difference_kept"] for p in flips), 2),
            "rent_cash_left_monthly_all": round(
                sum(p["rental"]["cash_left_monthly"] for p in rentals), 2
            ),
        },
        "best_flip": ranked[0] if ranked and ranked[0]["flip"]["difference_kept"] is not None else None,
        "properties": ranked,
        "rule": "Start with the purchase price. Find a buyer who pays more than all-in cost. Keep the difference.",
    }
