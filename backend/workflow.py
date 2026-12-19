"""Workflow search (Deo, 2026-12-18): one search runs the whole flow.

Type a product once and DeoShop does every step: search your own
catalog, search real-world salepoints (live OfferUp/Poshmark asking
evidence, honest badges for blocked/needs-key channels), score the
matches with that evidence, and rank every way to sell by what you
keep. Plain steps, no dead ends, nothing guessed: asking is never
labelled sold and blocked channels never get an invented price.
"""

from __future__ import annotations


def _haystack(item: dict) -> str:
    meta = item.get("meta") if isinstance(item.get("meta"), dict) else {}
    parts = [item.get("title"), item.get("description"), item.get("category"),
             item.get("condition"), item.get("location"), item.get("source"),
             item.get("notes")]
    parts += [str(t) for t in (item.get("tags") or [])]
    for k, v in meta.items():
        parts += [str(k), str(v)]
    return " ".join(str(p) for p in parts if p).lower()


def match_catalog(items: list[dict], query: str) -> list[dict]:
    """Your products matching every word typed (same rule as the
    catalog search in the UI), ranked by likely profit."""
    words = query.strip().lower().split()
    if not words:
        return []
    matched = [i for i in items if all(w in _haystack(i) for w in words)]
    return sorted(matched,
                  key=lambda i: (-(i.get("likely_profit") if i.get("likely_profit") is not None else -1e18),
                                 str(i.get("title") or "")))


def rank_by_keep(catalog_matches: list[dict], salepoint_result: dict) -> list[dict]:
    """Every way to sell, one ranked list by what you keep.

    Live channels rank by net keep at their asking median (after
    typical fees and buy-in, before shipping). Your matching products
    rank by likely profit (profit x chance it sells). Channels with
    no live price evidence stay in the list, unranked at the end with
    their honest status — never a guessed keep.
    """
    rows = []
    for c in salepoint_result.get("channels", []):
        keep = c.get("net_keep_at_median")
        rows.append({
            "kind": "channel", "key": c.get("key"), "label": c.get("label"),
            "status": c.get("status"), "keep": keep,
            "asking_median": c.get("asking_median"),
            "evidence_count": c.get("evidence_count") or 0,
            "search_url": c.get("search_url"), "note": c.get("note"),
            "plain": (f"Sell on {c.get('label')} — asking about "
                      f"${c.get('asking_median'):,.2f}, you keep about ${keep:,.2f}"
                      if keep is not None and c.get("asking_median") is not None
                      else f"{c.get('label')} — open by hand, no live price here"),
        })
    for i in catalog_matches:
        keep = i.get("likely_profit")
        rows.append({
            "kind": "your_product", "key": i.get("id"), "label": i.get("title"),
            "status": "in_your_shop", "keep": keep,
            "asking_median": i.get("sale_price"),
            "evidence_count": len(i.get("comps") or []),
            "search_url": None, "note": None,
            "probability_pct": i.get("probability_pct"),
            "plain": (f"Your product “{i.get('title')}” — likely profit "
                      f"${keep:,.2f} ({i.get('probability_pct')}% chance it sells)"
                      if keep is not None else
                      f"Your product “{i.get('title')}” — needs pricing first"),
        })
    priced = sorted([r for r in rows if r["keep"] is not None],
                    key=lambda r: -r["keep"])
    unpriced = [r for r in rows if r["keep"] is None]
    return priced + unpriced


def verdict(query: str, catalog_matches: list[dict],
            salepoint_result: dict, ranked: list[dict]) -> str:
    ev = salepoint_result.get("evidence") or {}
    best = next((r for r in ranked if r["keep"] is not None), None)
    bits = []
    if catalog_matches:
        bits.append(f"{len(catalog_matches)} of your products match “{query}”")
    else:
        bits.append(f"Nothing in your shop matches “{query}” yet — add it and it joins the ranking")
    if ev.get("listings_found"):
        bits.append(f"{ev['listings_found']} live asking listings on "
                    f"{' + '.join(ev.get('live_channels') or [])}, "
                    f"asking about ${ev['asking_median']:,.2f}")
    else:
        bits.append("no live asking listings found — open a channel below by hand")
    if best:
        bits.append(f"best keep: {best['label']} at about ${best['keep']:,.2f}")
    return ". ".join(bits) + "."


def steps(query: str, catalog_matches: list[dict],
          salepoint_result: dict, ranked: list[dict]) -> list[dict]:
    ev = salepoint_result.get("evidence") or {}
    live = ev.get("live_channels") or []
    return [
        {"step": 1, "label": "Search your shop",
         "status": "done",
         "detail": (f"{len(catalog_matches)} matching product(s) found"
                    if catalog_matches else
                    "No match in your shop yet — the salepoints below still price it")},
        {"step": 2, "label": "Search where it sells",
         "status": "done",
         "detail": (f"{ev.get('listings_found', 0)} live asking listings on "
                    f"{' + '.join(live)}" if live else
                    "No live listings answered — blocked channels open by hand")},
        {"step": 3, "label": "Score the chance it sells",
         "status": "done",
         "detail": ("Your matching products re-scored with the live evidence"
                    if catalog_matches else
                    "Add the product and its chance uses this evidence")},
        {"step": 4, "label": "Rank by what you keep",
         "status": "done",
         "detail": f"{sum(1 for r in ranked if r['keep'] is not None)} priced way(s) to sell, best keep first"},
    ]
