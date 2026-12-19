"""Highest-resale start board (Deo, 2026-12-18).

"deoshop start with search of craigslist, facebook marketplace items
that show highest resale value" — DeoShop opens on the hunt: search
Craigslist + Facebook Marketplace first, ranked by resale value.

Honesty, verified live 2026-12-18:
- Craigslist free-stuff page answers 200 but renders listings in
  JavaScript only; its RSS feed answers HTTP 403. No legit keyless
  listing feed — hand-open links, never scraped around.
- Facebook Marketplace is login-walled — hand-open links only.
So CL/FB are named start sources with real search links (free
sections first) and a paste-a-listing flow: paste what you found
(title, price, link) and it is scored instantly against live
OfferUp/Poshmark asking evidence. The ranked board itself is built
from those live sources across resale categories, highest keep
first, free/cheap buy-in first. Asking is never labelled sold; no
price is ever guessed for a blocked source.
"""

from __future__ import annotations

import json
import urllib.parse
import uuid
from datetime import datetime, timezone

from . import salepoints, store

# Resale categories the board searches live, free-first staples.
BOARD_SEARCHES = [
    "wooden dresser", "sofa", "dining table", "wooden bookshelf",
    "bicycle", "flat screen tv", "game console", "camera",
]

START_SOURCES = [
    {
        "key": "craigslist", "label": "Craigslist", "access": "blocked",
        "badge": "OPEN BY HAND",
        "note": ("Craigslist listings load in the browser only and its feed "
                 "blocks automated reads (HTTP 403, verified 2026-12-18). "
                 "Open the free section by hand, then paste what you find "
                 "below — DeoShop scores its resale value. No price is guessed."),
        "free_url": "https://newyork.craigslist.org/search/zip",
        "search_url": lambda q: (
            "https://newyork.craigslist.org/search/sss?query="
            + urllib.parse.quote_plus(q.strip()) if q.strip()
            else "https://newyork.craigslist.org/search/zip"),
    },
    {
        "key": "facebook_marketplace", "label": "Facebook Marketplace",
        "access": "login_walled", "badge": "OPEN BY HAND",
        "note": ("Facebook Marketplace needs your Facebook login — DeoShop "
                 "never signs in for you. Open it by hand, then paste what "
                 "you find below and DeoShop scores its resale value. "
                 "No price is guessed."),
        "free_url": "https://www.facebook.com/marketplace/search/?query=free",
        "search_url": lambda q: (
            "https://www.facebook.com/marketplace/search/?query="
            + urllib.parse.quote_plus(q.strip()) if q.strip()
            else "https://www.facebook.com/marketplace/search/?query=free"),
    },
]


def start_sources(query: str = "") -> list[dict]:
    return [{
        "key": s["key"], "label": s["label"], "access": s["access"],
        "badge": s["badge"], "note": s["note"],
        "free_url": s["free_url"], "search_url": s["search_url"](query),
    } for s in START_SOURCES]



def _best(result: dict) -> dict | None:
    """Best live channel by net keep, with ITS OWN asking median.

    Never mix the overall median with the best channel's keep —
    that pairing invented money Denise caught on the walk.
    """
    best = None
    for c in result.get("channels", []):
        keep = c.get("net_keep_at_median")
        if keep is not None and (best is None or keep > best["keep"]):
            best = {"label": c["label"], "keep": keep,
                    "asking_median": c.get("asking_median")}
    return best

def _opportunities(search: str, result: dict) -> list[dict]:
    """Live listings in one category -> buy-low opportunities.

    Resale value is the best live channel's net keep at its asking
    median with a free buy-in; a listing's keep estimate is that
    minus what the listing asks. Labelled estimate, asking-based.
    """
    ev = result.get("evidence") or {}
    best = _best(result)
    best_keep_free = best["keep"] if best else None
    rows = []
    for channel in result.get("channels", []):
        for listing in channel.get("listings", []):
            keep = (round(best_keep_free - listing["price"], 2)
                    if best_keep_free is not None else None)
            rows.append({
                "search": search, "title": listing["title"],
                "asking_price": listing["price"],
                "place": listing.get("place") or "",
                "url": listing.get("url") or "",
                "found_on": channel["label"],
                "resale_median": best["asking_median"] if best else None,
                "best_resale_channel": best["label"] if best else None,
                "keep_estimate": keep,
                "plain": (
                    f"“{listing['title']}” asks ${listing['price']:,.2f} on "
                    f"{channel['label']}; {search} resells asking about "
                    f"${best['asking_median']:,.2f} on {best['label']} "
                    f"— keep about ${keep:,.2f} "
                    "if you buy it and resell at the going rate"
                    if keep is not None and best and best["asking_median"] is not None
                    else f"“{listing['title']}” asks ${listing['price']:,.2f} "
                         f"on {channel['label']} — resale price not proven yet"),
            })
    return rows


def rank_opportunities(rows: list[dict]) -> list[dict]:
    """Highest keep first; free/cheap buy-in wins ties (free-first)."""
    priced = [r for r in rows if r.get("keep_estimate") is not None]
    unpriced = [r for r in rows if r.get("keep_estimate") is None]
    priced.sort(key=lambda r: (-r["keep_estimate"], r["asking_price"],
                               r["title"].lower()))
    return priced + unpriced


def board(service, refresh: bool = False) -> dict:
    """Ranked highest-resale board from live-source categories.

    Cached evidence only unless refresh asks for one live attempt
    per category (each search itself caches 6 hours).
    """
    categories, rows, searched = [], [], False
    for search in BOARD_SEARCHES:
        result = service.cached(search)
        if result is None and refresh:
            result = service.search(search, 0)
            searched = True
        if result is None:
            categories.append({"search": search, "status": "not_searched",
                               "listings_found": 0, "asking_median": None,
                               "best_channel": None, "best_keep_free": None})
            continue
        ev = result.get("evidence") or {}
        categories.append({
            "search": search,
            "status": "live" if ev.get("listings_found") else "no_results",
            "listings_found": ev.get("listings_found") or 0,
            "asking_median": ev.get("asking_median"),
            "best_channel": (_best(result) or {}).get("label"),
            "best_keep_free": (_best(result) or {}).get("keep"),
            "searched_at": result.get("searched_at"),
        })
        rows += _opportunities(search, result)
    categories.sort(key=lambda c: -(c["best_keep_free"]
                                    if c["best_keep_free"] is not None else -1e18))
    ranked = rank_opportunities(rows)
    return {
        "searched": searched or any(c["status"] != "not_searched" for c in categories),
        "start_sources": start_sources(),
        "categories": categories,
        "opportunities": ranked[:24],
        "note": ("Ranked by estimated keep: best live resale channel at its "
                 "asking median, minus what the listing asks. Asking prices "
                 "are not sold prices; fees are typical estimates; before "
                 "shipping. Check a listing is really the same kind of thing "
                 "before you buy — covers and parts ask less than the real item. "
                 "Craigslist + Facebook Marketplace open by hand "
                 "above — paste a find and it joins this ranking scored."),
    }


# --- Paste-a-listing: score a Craigslist / Facebook find ---

def _pastes_path():
    return store.data_dir() / "resale_pastes.json"


def list_pastes() -> list[dict]:
    path = _pastes_path()
    if not path.exists():
        return []
    try:
        rows = json.loads(path.read_text())
    except (ValueError, OSError):
        return []
    return rank_opportunities(rows) if rows else []


def _save_pastes(rows: list[dict]) -> None:
    path = _pastes_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, indent=2))


def score_paste(service, source: str, title: str, price: float,
                url: str = "") -> dict:
    """Score a pasted CL/FB listing against live salepoint evidence."""
    query = salepoints.clean_query(title) or title.strip()
    result = service.search(query, price)
    ev = result.get("evidence") or {}
    best = _best(result)
    keep = best["keep"] if best else None
    source_label = {"craigslist": "Craigslist",
                    "facebook_marketplace": "Facebook Marketplace"}.get(
                        source, "Pasted listing")
    if keep is None:
        verdict = (f"No live resale price proven for “{title}” yet — open a "
                   "salepoint below by hand before you pay anything.")
    elif keep > 0:
        verdict = (f"Worth grabbing: pay ${price:,.2f} on {source_label}, "
                   f"resell asking about ${best['asking_median']:,.2f} on "
                   f"{best['label']}, keep about ${keep:,.2f} after "
                   "typical fees, before shipping.")
    else:
        verdict = (f"Skip it at ${price:,.2f}: resale asking about "
                   f"${best['asking_median']:,.2f} on {best['label']} "
                   "leaves keep about "
                   f"${keep:,.2f} after typical fees — free or cheaper only.")
    row = {
        "id": uuid.uuid4().hex[:12], "source": source,
        "source_label": source_label, "title": title.strip(),
        "asking_price": float(price), "url": url.strip(),
        "search": query, "found_on": source_label, "place": "",
        "resale_median": best["asking_median"] if best else None,
        "best_resale_channel": best["label"] if best else None,
        "keep_estimate": keep, "verdict": verdict,
        "plain": verdict,
        "pasted_at": datetime.now(timezone.utc).isoformat(),
    }
    rows = []
    path = _pastes_path()
    if path.exists():
        try:
            rows = json.loads(path.read_text())
        except (ValueError, OSError):
            rows = []
    rows.append(row)
    _save_pastes(rows)
    return {"paste": row, "salepoints": result,
            "start_sources": start_sources(query),
            "ranked_pastes": list_pastes()}


def delete_paste(paste_id: str) -> bool:
    path = _pastes_path()
    if not path.exists():
        return False
    try:
        rows = json.loads(path.read_text())
    except (ValueError, OSError):
        return False
    kept = [r for r in rows if r.get("id") != paste_id]
    if len(kept) == len(rows):
        return False
    _save_pastes(kept)
    return True
