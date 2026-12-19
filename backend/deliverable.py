"""Online deliverable flip goods (Deo, 2026-12-19).

"Search for online deliverable goods that we can flip, add them
automatically when we hit find, an animated search graphic realtime
of location and product items, on click details."

Find searches live online listings (OfferUp + Poshmark public asking
evidence; eBay needs-key, Marketplace/Craigslist/Etsy/Walmart
open-by-hand honest badges — never faked, asking labelled asking).
A listing is flippable when buying at its asking price and reselling
at the best live channel's asking median leaves keep > 0 after
typical fees, before shipping. Flippable items auto-add to the
catalog on Find: upsert by listing link, never duplicates, tagged
with their source, scored like everything else. The response carries
a realtime event stream (steps, places, items) the UI animates as a
radar sweep — places and product items popping in as they arrive.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from . import resale, salepoints, store

MAX_AUTO_ADD = 24


def _listing_key(row: dict) -> str:
    if row.get("url"):
        return "url:" + row["url"].strip().lower()
    raw = f"{row.get('found_on')}|{row.get('title')}|{row.get('asking_price')}"
    return "hash:" + hashlib.sha256(raw.encode()).hexdigest()[:16]


def flippable(rows: list[dict], max_price: float | None = None) -> list[dict]:
    """Keep > 0 after typical fees (before shipping), free/cheap first
    on ties, highest keep first. Unpriced rows never auto-add."""
    out = [r for r in rows
           if r.get("keep_estimate") is not None and r["keep_estimate"] > 0
           and (max_price is None or r["asking_price"] <= max_price)]
    return resale.rank_opportunities(out)[:MAX_AUTO_ADD]


def _item_fields(row: dict, query: str) -> dict:
    place = row.get("place") or "Online — check listing for delivery"
    return {
        "title": row["title"],
        "category": query,
        "condition": "",
        "location": place,
        "source": row["found_on"],
        "buy_in": row["asking_price"],
        "requested_price": row.get("resale_median"),
        "market_max": row.get("resale_median"),
        "description": (
            f"Online deliverable flip find. Asks ${row['asking_price']:,.2f} "
            f"on {row['found_on']} ({place}); resells asking about "
            f"${row['resale_median']:,.2f} on {row['best_resale_channel']} — "
            f"keep about ${row['keep_estimate']:,.2f} after typical fees, "
            "before shipping. Asking prices, not sold prices. Check the "
            "listing for delivery/shipping before you buy."),
        "tags": ["deliverable", "flip", row["found_on"].lower()],
        "meta": {
            "source_system": "deliverable_find",
            "listing_key": _listing_key(row),
            "listing_url": row.get("url") or "",
            "found_on": row["found_on"],
            "place": place,
            "asking_price": row["asking_price"],
            "price_kind": "asking",
            "resale_median": row.get("resale_median"),
            "best_resale_channel": row.get("best_resale_channel"),
            "keep_estimate": row.get("keep_estimate"),
            "deliverable": "online — delivery/shipping per listing, check before buying",
            "found_at": datetime.now(timezone.utc).isoformat(),
        },
    }


def auto_add(rows: list[dict], query: str) -> dict:
    """Upsert flippable listings into the catalog. Never duplicates;
    your notes on an existing item are preserved."""
    items = store.list_items()
    by_key = {}
    for item in items:
        meta = item.get("meta") if isinstance(item.get("meta"), dict) else {}
        if meta.get("listing_key"):
            by_key[meta["listing_key"]] = item
    added, updated, unchanged, touched = 0, 0, 0, []
    for row in rows:
        fields = _item_fields(row, query)
        key = fields["meta"]["listing_key"]
        existing = by_key.get(key)
        if existing is None:
            item = store.add_item({**fields, "notes": "", "seed": False})
            by_key[key] = item
            added += 1
            touched.append(item)
            continue
        changed = any(existing.get(k) != v for k, v in fields.items()
                      if k != "meta")
        if changed:
            merged = {**existing, **fields, "id": existing["id"],
                      "notes": existing.get("notes", "")}
            store.update_item(existing["id"], merged)
            updated += 1
            touched.append(store.get_item(existing["id"]))
        else:
            unchanged += 1
            touched.append(existing)
    return {"added": added, "updated": updated, "unchanged": unchanged,
            "items": touched}


def _events(query: str, result: dict, flips: list[dict],
            counts: dict) -> list[dict]:
    """Realtime stream the UI animates: sweep steps, then each place
    and product item as it arrives, staggered delays."""
    events = [
        {"kind": "step", "label": f"Searching online for “{query}”",
         "detail": "OfferUp + Poshmark live asking listings", "delay_ms": 0},
    ]
    delay = 350
    for channel in result.get("channels", []):
        if channel["access"] != "live":
            events.append({
                "kind": "channel", "label": channel["label"],
                "status": channel["status"],
                "detail": "open by hand — no price guessed",
                "delay_ms": delay})
            delay += 180
    places = []
    for row in flips:
        place = row.get("place") or "Online"
        if place not in places:
            places.append(place)
            events.append({"kind": "place", "label": place,
                           "detail": f"finds near {place}",
                           "delay_ms": delay})
            delay += 220
        events.append({
            "kind": "item", "label": row["title"],
            "detail": (f"asks ${row['asking_price']:,.2f} on "
                       f"{row['found_on']} · keep about "
                       f"${row['keep_estimate']:,.2f}"),
            "place": place, "found_on": row["found_on"],
            "asking_price": row["asking_price"],
            "keep_estimate": row["keep_estimate"],
            "url": row.get("url") or "", "delay_ms": delay})
        delay += 260
    events.append({
        "kind": "step", "label": "Added to your shop",
        "detail": (f"{counts['added']} new, {counts['updated']} updated, "
                   f"{counts['unchanged']} already there — tap any item "
                   "for details"),
        "delay_ms": delay})
    return events


def find(service, query: str, max_price: float | None = None) -> dict:
    """One Find tap: live search -> flippable -> auto-add -> events."""
    query = salepoints.clean_query(query) or query.strip()
    result = service.search(query, 0)
    rows = resale._opportunities(query, result)
    flips = flippable(rows, max_price)
    counts = auto_add(flips, query)
    ev = result.get("evidence") or {}
    if flips:
        verdict = (f"{len(flips)} flippable online find(s) for “{query}” — "
                   f"best keep about ${flips[0]['keep_estimate']:,.2f} on "
                   f"“{flips[0]['title']}”. Added to your shop automatically; "
                   "tap any item for details.")
    elif ev.get("listings_found"):
        verdict = (f"{ev['listings_found']} live asking listing(s) for "
                   f"“{query}”, none leaves keep after typical fees at "
                   "today's asking prices — nothing added. Try plainer "
                   "words or open a channel by hand below.")
    else:
        verdict = (f"No live asking listings answered for “{query}” — "
                   "nothing added, no price guessed. Open a channel by "
                   "hand below.")
    return {
        "query": query, "max_price": max_price, "verdict": verdict,
        "listings_found": ev.get("listings_found") or 0,
        "flippable": flips, "counts": {k: counts[k] for k in
                                       ("added", "updated", "unchanged")},
        "items": counts["items"], "events": _events(query, result, flips, counts),
        "channels": result.get("channels", []), "salepoints": result,
        "note": ("Asking prices are what sellers ask today, not proof of a "
                 "sale. Keep is after typical fees, before shipping — "
                 "check each listing for delivery/shipping. Blocked "
                 "channels open by hand; no price is ever guessed."),
    }
