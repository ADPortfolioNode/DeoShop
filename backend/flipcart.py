"""Flip cart + full flip workflow (Deo, 2026-12-19).

"Suite should find rate and display it, prepare to add flip to the
cart. Flip is FULL flip workflow, automated or confirmed: flip
selected items by finding people looking to purchase target item —
retail bulk purchasers, merchants looking for products, etc. Make a
solution to bring these together."

The cart holds selected items with their flip RATE displayed (keep
per dollar in, chance it sells, likely keep) and cart totals. The
full workflow runs: find item -> rate -> cart -> find buyers ->
confirm/automated -> list/offer -> sale -> keep ledger.

Buyer matching brings sellers and buyers together honestly:
- Buyers already on file whose wants match the item, ranked by the
  top price they pay.
- Live demand evidence from cached salepoints/Trends (never faked).
- Buyer channels as cards: retail bulk purchasers, merchants looking
  for products, marketplace buyers, wanted ads — real search links
  to open by hand where automated reads are blocked/login-walled.
- Outreach + listing drafts are PREPARED for Deo's exact-text
  approval. Nothing is ever sent or listed without his word, in
  either mode. Automated mode prepares everything in one tap;
  confirm mode waits for his tap at each step.
"""

from __future__ import annotations

import json
import urllib.parse
from datetime import datetime, timezone

from . import salepoints, store

STEPS = [
    ("find", "Find the item"),
    ("rate", "Rate the flip"),
    ("cart", "Add to flip cart"),
    ("buyers", "Find people looking to purchase"),
    ("confirm", "Confirm or automate"),
    ("offer", "List it / make the offer"),
    ("sale", "Sale"),
    ("ledger", "Keep goes in the ledger"),
]


def _path():
    return store.data_dir() / "flip_cart.json"


def _load() -> dict:
    path = _path()
    if path.exists():
        try:
            data = json.loads(path.read_text())
            if isinstance(data, dict):
                return {"item_ids": data.get("item_ids") or [],
                        "mode": data.get("mode") or "confirm",
                        "prepared": data.get("prepared") or {},
                        "confirmed_steps": data.get("confirmed_steps") or []}
        except (ValueError, OSError):
            pass
    return {"item_ids": [], "mode": "confirm", "prepared": {},
            "confirmed_steps": []}


def _save(state: dict) -> dict:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2))
    return state


def flip_rate(item: dict) -> dict:
    """The rate, displayed plainly: keep per dollar in + chance."""
    buy_in = float(item.get("buy_in") or 0)
    keep = item.get("likely_profit")
    if keep is None:
        keep = item.get("profit")
    chance = item.get("probability_pct")
    if buy_in <= 0:
        rate_pct, rate_label = None, "FREE in — every keep dollar is profit"
    elif keep is None:
        rate_pct, rate_label = None, "needs pricing before a rate"
    else:
        rate_pct = round(keep / buy_in * 100, 1)
        rate_label = f"{rate_pct:.0f}% likely return on ${buy_in:,.2f} in"
    return {
        "buy_in": buy_in, "keep": keep, "chance_pct": chance,
        "rate_pct": rate_pct, "rate_label": rate_label,
        "sale_price": item.get("sale_price"),
        "plain": (f"Flip rate: {rate_label}"
                  + (f", {chance}% chance it sells" if chance is not None else "")
                  + (f", likely keep ${keep:,.2f}" if keep is not None else "")),
    }


def buyer_channels(item: dict) -> list[dict]:
    """People looking to purchase, by channel. Real links, honest
    badges; blocked/login-walled channels open by hand."""
    q = salepoints.clean_query(item.get("title", "")) or item.get("title", "")
    enc = urllib.parse.quote_plus(q)
    return [
        {"key": "bulk_purchasers", "label": "Retail bulk purchasers",
         "kind": "bulk buyers", "badge": "OPEN BY HAND",
         "note": "Wholesale/bulk buyers who purchase lots for resale. "
                 "Search who is buying this category, then use the "
                 "prepared outreach draft — nothing sends without "
                 "your exact-text approval.",
         "url": f"https://www.google.com/search?q={enc}+bulk+buyer+wholesale+purchaser"},
        {"key": "merchants", "label": "Merchants looking for products",
         "kind": "merchants", "badge": "OPEN BY HAND",
         "note": "Shops and merchants stocking this kind of product. "
                 "Find local merchants, offer the lot at your sale "
                 "price with the prepared draft.",
         "url": f"https://www.google.com/search?q={enc}+wholesale+supplier+merchant+buying"},
        {"key": "marketplace_buyers", "label": "Facebook Marketplace buyers",
         "kind": "marketplace", "badge": "OPEN BY HAND",
         "note": "Login-walled — open by hand, list it or answer "
                 "buyers there. No buyer is invented here.",
         "url": f"https://www.facebook.com/marketplace/search/?query={enc}"},
        {"key": "craigslist_wanted", "label": "Craigslist wanted ads",
         "kind": "wanted ads", "badge": "OPEN BY HAND",
         "note": "People posting wanted ads for this item. Craigslist "
                 "blocks automated reads — open by hand.",
         "url": f"https://newyork.craigslist.org/search/waa?query={enc}"},
        {"key": "ebay_buyers", "label": "eBay buyers (sold evidence)",
         "kind": "marketplace", "badge": "NEEDS API KEY",
         "note": "Sold listings show real buyer demand; live sold "
                 "data needs an eBay API key. Open sold listings "
                 "by hand — no price guessed.",
         "url": f"https://www.ebay.com/sch/i.html?_nkw={enc}&LH_Sold=1&LH_Complete=1"},
        {"key": "offerup_buyers", "label": "OfferUp buyers",
         "kind": "marketplace", "badge": "LIVE PRICES",
         "note": "Live asking listings prove buyers shop here; list "
                 "yours just under the going rate.",
         "url": f"https://offerup.com/search?q={enc}"},
        {"key": "poshmark_buyers", "label": "Poshmark buyers",
         "kind": "marketplace", "badge": "LIVE PRICES",
         "note": "Live asking listings prove buyers shop here.",
         "url": f"https://poshmark.com/search?query={urllib.parse.quote(q)}"},
    ]


def matched_buyers(item: dict, buyers: list[dict]) -> list[dict]:
    """Buyers on file looking for this item, top payer first."""
    title = (item.get("title") or "").lower()
    words = set(title.split())
    out = []
    for b in buyers:
        wants = [str(w).lower() for w in (b.get("wants") or [])]
        hit = any(w and (w in title or any(word in w for word in words
                                           if len(word) > 3))
                  for w in wants)
        same_item = b.get("item_id") == item.get("id")
        if hit or same_item:
            out.append({**b, "matched_on": "this item" if same_item
                        else "wants match"})
    return sorted(out, key=lambda b: -(b.get("max_price") or 0))


def outreach_draft(item: dict, rate: dict, seller: dict) -> dict:
    """Prepared, never sent. Deo approves exact text first."""
    price = rate.get("sale_price")
    price_text = f"${price:,.2f}" if price is not None else "a fair price"
    subject = f"For sale: {item.get('title')} — {price_text}"
    body = (
        f"Hello,\n\nI have {item.get('title')} available"
        + (f" in {item['location']}" if item.get("location") else "")
        + f", offered at {price_text}. "
        "Happy to sell single or as part of a lot for bulk purchasers "
        "and merchants.\n\n"
        + (f"{item['description']}\n\n" if item.get("description") else "")
        + f"Reply here or contact {seller.get('name', 'Anthony Dickerson')}"
        + (f" at {seller['contact']}" if seller.get("contact") else "")
        + ".\n\nThank you,\n"
        + seller.get("name", "Anthony Dickerson"))
    listing = {
        "title": item.get("title"),
        "price": price,
        "description": item.get("description") or item.get("title"),
        "location": item.get("location") or "",
        "photos": item.get("photos") or [],
    }
    return {"subject": subject, "body": body, "listing": listing,
            "status": "prepared — not sent, needs your exact-text approval"}


def cart_view(scored_items: list[dict], buyers: list[dict],
              demand: dict | None = None) -> dict:
    state = _load()
    by_id = {i["id"]: i for i in scored_items}
    rows = []
    for item_id in state["item_ids"]:
        item = by_id.get(item_id)
        if item is None:
            continue
        rate = flip_rate(item)
        rows.append({
            "item": item, "rate": rate,
            "matched_buyers": matched_buyers(item, buyers),
            "buyer_channels": buyer_channels(item),
            "prepared": state["prepared"].get(item_id),
        })
    totals = {
        "items": len(rows),
        "money_in": round(sum(r["rate"]["buy_in"] for r in rows), 2),
        "likely_keep": round(sum(r["rate"]["keep"] or 0 for r in rows), 2),
        "sale_total": round(sum(r["rate"]["sale_price"] or 0 for r in rows), 2),
    }
    totals["cart_rate_pct"] = (
        round(totals["likely_keep"] / totals["money_in"] * 100, 1)
        if totals["money_in"] > 0 else None)
    totals["plain"] = (
        f"{totals['items']} item(s) in the flip cart · "
        f"${totals['money_in']:,.2f} in · likely keep "
        f"${totals['likely_keep']:,.2f}"
        + (f" · cart flip rate {totals['cart_rate_pct']:.0f}%"
           if totals["cart_rate_pct"] is not None
           else " · free in, every keep dollar is profit"))
    prepared_all = bool(rows) and all(r["prepared"] for r in rows)
    buyers_found = any(r["matched_buyers"] for r in rows)
    step_state = {
        "find": bool(rows), "rate": bool(rows), "cart": bool(rows),
        "buyers": buyers_found or prepared_all,
        "confirm": state["mode"] == "automated" or "confirm" in state["confirmed_steps"],
        "offer": prepared_all,
        "sale": False, "ledger": False,
    }
    steps = [{"key": k, "label": label,
              "status": "done" if step_state[k] else "waiting",
              "detail": _step_detail(k, rows, totals, state, buyers_found)}
             for k, label in STEPS]
    return {"mode": state["mode"], "rows": rows, "totals": totals,
            "steps": steps, "demand": demand,
            "note": ("Automated mode prepares drafts and listings in one "
                     "tap; confirm mode waits for your tap each step. "
                     "Either way nothing is sent or listed without your "
                     "exact-text approval, and no buyer is ever invented.")}


def _step_detail(key, rows, totals, state, buyers_found):
    return {
        "find": f"{len(rows)} item(s) selected" if rows else "Hit Find & add, then add flips to the cart",
        "rate": totals["plain"] if rows else "Rate shows per item once selected",
        "cart": f"{len(rows)} in cart" if rows else "Cart is empty",
        "buyers": ("Buyers on file match" if buyers_found else
                   "Channels + drafts ready below" if rows else "Add an item first"),
        "confirm": ("Automated — prepares everything, you approve sends"
                    if state["mode"] == "automated"
                    else "Confirm mode — your tap each step"),
        "offer": ("Drafts prepared, awaiting your approval"
                  if rows and all(r["prepared"] for r in rows)
                  else "Tap Prepare flip to draft listing + outreach"),
        "sale": "Waiting on a real buyer — never faked",
        "ledger": "Keep records in the ledger when a sale lands",
    }[key]


def add_to_cart(item_id: str) -> dict:
    state = _load()
    if item_id not in state["item_ids"]:
        state["item_ids"].append(item_id)
        _save(state)
    return state


def remove_from_cart(item_id: str) -> dict:
    state = _load()
    state["item_ids"] = [i for i in state["item_ids"] if i != item_id]
    state["prepared"].pop(item_id, None)
    return _save(state)


def set_mode(mode: str) -> dict:
    if mode not in ("automated", "confirm"):
        raise ValueError("mode must be automated or confirm")
    state = _load()
    state["mode"] = mode
    return _save(state)


def confirm_step(step: str) -> dict:
    state = _load()
    if step not in state["confirmed_steps"]:
        state["confirmed_steps"].append(step)
        _save(state)
    return state


def prepare(scored_items: list[dict], seller: dict) -> dict:
    """Prepare listing + outreach drafts for every cart item.
    Automated or confirmed — preparation only, nothing sent."""
    state = _load()
    by_id = {i["id"]: i for i in scored_items}
    for item_id in state["item_ids"]:
        item = by_id.get(item_id)
        if item is None:
            continue
        draft = outreach_draft(item, flip_rate(item), seller)
        draft["prepared_at"] = datetime.now(timezone.utc).isoformat()
        draft["mode"] = state["mode"]
        state["prepared"][item_id] = draft
    return _save(state)
