"""Real-world salepoints search (Deo, 2026-12-18).

"deoshop searches realworld salepoints for products" — for a product,
find the real places/channels where it actually sells, with evidence.

Honesty rules, same as trends.py:
- Live price evidence only where a public, keyless page genuinely
  answers. Verified 2026-12-18 from this machine:
  * OfferUp public search — LIVE (200, listing titles/prices/places
    in the page's own JSON).
  * Poshmark public search — LIVE (200, listing links + asking prices).
  * eBay / Mercari / Craigslist / Etsy public search — BLOCKED
    (HTTP 403 to automated reads). eBay sold prices need its API key.
  * Walmart — BLOCKED (HTTP 412). Facebook Marketplace — login-walled.
- Blocked/needs-key channels still show as salepoints with a real
  search link to open by hand and their honest status. No price is
  ever invented for them.
- Asking prices are labelled asking, never sold. Fees are labelled
  typical estimates to check on the channel; net keep is before
  shipping, which varies and is never guessed.
- One attempt per channel per search; a 403/429 is recorded as
  honest status, never retried in a loop. Results cache 6 hours;
  scoring reads the cache only, never the network.
"""

from __future__ import annotations

import html
import json
import re
import statistics
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from . import store

CACHE_TTL_HOURS = 6
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
MAX_LISTINGS = 8


def _q(query: str) -> str:
    return urllib.parse.quote_plus(query.strip())


# Channel directory: every real place this kind of product sells.
# fee_rate/fee_flat are TYPICAL seller-fee estimates (labelled as such
# in every response) — the channel's own page is the authority.
CHANNELS = [
    {
        "key": "offerup", "label": "OfferUp", "kind": "resale marketplace",
        "access": "live", "fee_rate": 0.129, "fee_flat": 0.0,
        "fee_note": "Typical shipped-sale fee about 12.9%; local pickup sales are free. Check OfferUp for current fees.",
        "shipping_note": "Local pickup free; shipped sales buyer usually pays shipping.",
        "search_url": lambda q: f"https://offerup.com/search?q={_q(q)}",
        "access_note": "Live public search — real asking prices below.",
    },
    {
        "key": "poshmark", "label": "Poshmark", "kind": "resale marketplace",
        "access": "live", "fee_rate": 0.20, "fee_flat": 0.0,
        "fee_note": "Typical fee 20% on sales over $15 ($2.95 flat under $15). Check Poshmark for current fees.",
        "shipping_note": "Buyer pays shipping on Poshmark labels.",
        "search_url": lambda q: f"https://poshmark.com/search?query={urllib.parse.quote(q.strip())}",
        "access_note": "Live public search — real asking prices below.",
    },
    {
        "key": "ebay", "label": "eBay", "kind": "marketplace (sold prices)",
        "access": "needs_key", "fee_rate": 0.1325, "fee_flat": 0.40,
        "fee_note": "Typical final-value fee about 13.25% + $0.40 in most categories. Check eBay for current fees.",
        "shipping_note": "Seller sets shipping; buyer often pays.",
        "search_url": lambda q: f"https://www.ebay.com/sch/i.html?_nkw={_q(q)}&LH_Sold=1&LH_Complete=1",
        "access_note": "Sold-price evidence needs an eBay API key (public pages block automated reads, HTTP 403 verified 2026-12-18). Open the sold-listings link by hand — no price is guessed here.",
    },
    {
        "key": "facebook_marketplace", "label": "Facebook Marketplace", "kind": "local marketplace",
        "access": "login_walled", "fee_rate": 0.10, "fee_flat": 0.0,
        "fee_note": "Local sales free; shipped sales typical fee about 10%. Check Facebook for current fees.",
        "shipping_note": "Local pickup free; shipped sales vary.",
        "search_url": lambda q: f"https://www.facebook.com/marketplace/search/?query={_q(q)}",
        "access_note": "Login-walled — open the search link by hand. No price is guessed here.",
    },
    {
        "key": "mercari", "label": "Mercari", "kind": "resale marketplace",
        "access": "blocked", "fee_rate": 0.0, "fee_flat": 0.0,
        "fee_note": "Mercari moved fees to the buyer side; check Mercari for current seller costs.",
        "shipping_note": "Buyer-paid label options; varies.",
        "search_url": lambda q: f"https://www.mercari.com/search/?keyword={urllib.parse.quote(q.strip())}",
        "access_note": "Public pages block automated reads (HTTP 403 verified 2026-12-18). Open the search link by hand — no price is guessed here.",
    },
    {
        "key": "craigslist", "label": "Craigslist", "kind": "local classifieds",
        "access": "blocked", "fee_rate": 0.0, "fee_flat": 0.0,
        "fee_note": "Free to list for most goods.",
        "shipping_note": "Local pickup, no shipping.",
        "search_url": lambda q: f"https://newyork.craigslist.org/search/sss?query={_q(q)}",
        "access_note": "Public pages block automated reads (HTTP 403 verified 2026-12-18). Open the search link by hand — no price is guessed here.",
    },
    {
        "key": "etsy", "label": "Etsy", "kind": "handmade/vintage marketplace",
        "access": "blocked", "fee_rate": 0.065, "fee_flat": 0.20,
        "fee_note": "Typical transaction fee 6.5% + $0.20 listing. Check Etsy for current fees.",
        "shipping_note": "Seller sets shipping; buyer often pays.",
        "search_url": lambda q: f"https://www.etsy.com/search?q={_q(q)}",
        "access_note": "Public pages block automated reads (HTTP 403 verified 2026-12-18). Open the search link by hand — no price is guessed here.",
    },
    {
        "key": "walmart", "label": "Walmart Marketplace", "kind": "retail marketplace",
        "access": "blocked", "fee_rate": None, "fee_flat": 0.0,
        "fee_note": "Referral fee varies by category — check Walmart Seller Center.",
        "shipping_note": "Seller ships; varies.",
        "search_url": lambda q: f"https://www.walmart.com/search?q={_q(q)}",
        "access_note": "Public pages block automated reads (HTTP 412 verified 2026-12-18). Open the search link by hand — no price is guessed here.",
    },
]


def clean_query(title: str) -> str:
    """Product title -> search words (drop DEMO labels and asides)."""
    text = re.sub(r"\(.*?\)", " ", title or "")
    text = re.sub(r"\bDEMO\b", " ", text, flags=re.I)
    text = re.sub(r"[—–-].*$", " ", text) if "—" in text or "–" in text else text
    return re.sub(r"\s+", " ", text).strip()


def _price(value) -> float | None:
    try:
        price = float(str(value).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return price if price > 0 else None


def parse_offerup(body: str) -> list[dict]:
    """OfferUp search page -> listings from its own embedded JSON."""
    match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    if not match:
        return []
    try:
        data = json.loads(match.group(1))
    except ValueError:
        return []
    tiles = (((data.get("props") or {}).get("pageProps") or {})
             .get("searchFeedResponse") or {}).get("looseTiles") or []
    listings, seen = [], set()
    for tile in tiles:
        listing = (tile or {}).get("listing") or {}
        price = _price(listing.get("price"))
        title = (listing.get("title") or "").strip()
        lid = listing.get("listingId") or ""
        if price is None or not title or lid in seen:
            continue
        seen.add(lid)
        listings.append({
            "title": title,
            "price": price,
            "price_kind": "asking",
            "place": listing.get("locationName") or "",
            "url": f"https://offerup.com/item/detail/{lid}" if lid else "",
        })
    return listings[:MAX_LISTINGS]


def parse_poshmark(body: str) -> list[dict]:
    """Poshmark search page -> listing links + the asking price by them."""
    listings, seen = [], set()
    for match in re.finditer(r'href="(/listing/([^"]+))"', body):
        path, slug = match.group(1), match.group(2)
        if path in seen:
            continue
        segment = body[match.start():match.start() + 3000]
        price_match = re.search(r"\$([\d,]+(?:\.\d{2})?)", segment)
        if not price_match:
            continue
        price = _price(price_match.group(1))
        if price is None:
            continue
        seen.add(path)
        title = re.sub(r"-[0-9a-f]{20,}$", "", slug).replace("-", " ").strip()
        listings.append({
            "title": html.unescape(title) or "Poshmark listing",
            "price": price,
            "price_kind": "asking",
            "place": "",
            "url": "https://poshmark.com" + path,
        })
        if len(listings) >= MAX_LISTINGS:
            break
    return listings


_PARSERS = {"offerup": parse_offerup, "poshmark": parse_poshmark}


def _fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=12) as response:
        return response.read(4_000_000).decode("utf-8", "replace")


def net_keep(price: float | None, channel: dict, buy_in: float) -> float | None:
    """What you keep at a price, after typical fees and buy-in.

    Before shipping (varies, never guessed). None when the channel's
    fee is unknown — an honest blank beats a made-up number.
    """
    if price is None or channel.get("fee_rate") is None:
        return None
    fee = price * channel["fee_rate"] + channel.get("fee_flat", 0.0)
    if channel["key"] == "poshmark" and price <= 15:
        fee = 2.95
    return round(price - fee - float(buy_in or 0), 2)


def _channel_result(channel: dict, query: str, buy_in: float,
                    listings: list[dict], status: str, note: str,
                    fetched_at: str | None) -> dict:
    prices = sorted(l["price"] for l in listings)
    median = round(statistics.median(prices), 2) if prices else None
    return {
        "key": channel["key"],
        "label": channel["label"],
        "kind": channel["kind"],
        "access": channel["access"],
        "status": status,
        "note": note,
        "search_url": channel["search_url"](query),
        "fee_note": channel["fee_note"],
        "shipping_note": channel["shipping_note"],
        "listings": listings,
        "evidence_count": len(listings),
        "asking_median": median,
        "asking_low": prices[0] if prices else None,
        "asking_high": prices[-1] if prices else None,
        "net_keep_at_median": net_keep(median, channel, buy_in),
        "fetched_at": fetched_at,
    }


def directory(query: str, buy_in: float = 0) -> dict:
    """All salepoints with honest status, no network touched."""
    channels = [
        _channel_result(c, query, buy_in, [],
                        "not_searched" if c["access"] == "live" else c["access"],
                        c["access_note"] if c["access"] != "live"
                        else "Tap search to check live asking prices here.",
                        None)
        for c in CHANNELS
    ]
    return _wrap(query, buy_in, channels, searched=False)


def _wrap(query: str, buy_in: float, channels: list[dict], searched: bool) -> dict:
    live = [c for c in channels if c["evidence_count"]]
    prices = sorted(l["price"] for c in live for l in c["listings"])
    best = None
    for channel in live:
        keep = channel["net_keep_at_median"]
        if keep is not None and (best is None or keep > best["net_keep_at_median"]):
            best = channel
    return {
        "query": query,
        "buy_in": float(buy_in or 0),
        "searched": searched,
        "searched_at": datetime.now(timezone.utc).isoformat() if searched else None,
        "channels": channels,
        "evidence": {
            "live_channels": [c["label"] for c in live],
            "listings_found": len(prices),
            "asking_median": round(statistics.median(prices), 2) if prices else None,
            "asking_low": prices[0] if prices else None,
            "asking_high": prices[-1] if prices else None,
            "price_kind": "asking",
            "best_channel": best["label"] if best else None,
            "best_net_keep": best["net_keep_at_median"] if best else None,
            "best_asking_median": best["asking_median"] if best else None,
        },
        "note": (
            "Asking prices are what sellers ask today, not proof of a sale. "
            "Fees are typical estimates — check the channel. Net keep is "
            "before shipping. Blocked channels show a link to open by hand; "
            "no price is ever guessed."
        ),
    }


class SalepointService:
    """Live search + 6h cache. Fetcher injectable for fixture tests."""

    def __init__(self, fetcher=None):
        self.fetcher = fetcher or _fetch

    def _cache_path(self):
        return store.data_dir() / "salepoints_cache.json"

    def _read_cache(self) -> dict:
        path = self._cache_path()
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text())
        except (ValueError, OSError):
            return {}

    def cached(self, query: str) -> dict | None:
        entry = self._read_cache().get(query.strip().lower())
        if not entry:
            return None
        try:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(entry["searched_at"])
        except (KeyError, ValueError):
            return None
        return entry if age <= timedelta(hours=CACHE_TTL_HOURS) else None

    def search(self, query: str, buy_in: float = 0) -> dict:
        """One attempt per live channel. 403/429 = honest status."""
        query = query.strip()
        channels = []
        for channel in CHANNELS:
            if channel["access"] != "live":
                channels.append(_channel_result(
                    channel, query, buy_in, [], channel["access"],
                    channel["access_note"], None))
                continue
            url = channel["search_url"](query)
            try:
                body = self.fetcher(url)
            except urllib.error.HTTPError as exc:
                status = "rate_limited" if exc.code == 429 else "blocked"
                channels.append(_channel_result(
                    channel, query, buy_in, [], status,
                    f"{channel['label']} answered HTTP {exc.code} — no prices "
                    "used. Open the search link by hand.", None))
                continue
            except Exception as exc:  # network down etc. — honest, no retry
                channels.append(_channel_result(
                    channel, query, buy_in, [], "unavailable",
                    f"{channel['label']} could not be reached ({exc}) — no "
                    "prices used. Open the search link by hand.", None))
                continue
            listings = _PARSERS[channel["key"]](body)
            now = datetime.now(timezone.utc).isoformat()
            if listings:
                channels.append(_channel_result(
                    channel, query, buy_in, listings, "live",
                    channel["access_note"], now))
            else:
                channels.append(_channel_result(
                    channel, query, buy_in, [], "no_results",
                    f"{channel['label']} answered but no priced listings "
                    "matched — try plainer search words.", now))
        result = _wrap(query, buy_in, channels, searched=True)
        cache = self._read_cache()
        cache[query.lower()] = result
        path = self._cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache, indent=2))
        return result

    def status(self) -> dict:
        return {
            "cache_ttl_hours": CACHE_TTL_HOURS,
            "channels": [
                {"key": c["key"], "label": c["label"], "access": c["access"],
                 "note": c["access_note"]}
                for c in CHANNELS
            ],
            "note": "Live asking-price evidence from OfferUp + Poshmark public "
                    "search (verified 2026-12-18). eBay sold prices need an "
                    "API key; other channels block automated reads or are "
                    "login-walled and show hand-open links. Never faked.",
        }


def evidence_signal(result: dict | None) -> dict | None:
    """Cache result -> compact signal scoring can weigh."""
    if not result or not result.get("searched"):
        return None
    evidence = result.get("evidence") or {}
    if not evidence.get("listings_found"):
        return {"listings_found": 0, "asking_median": None,
                "live_channels": [], "searched_at": result.get("searched_at")}
    return {
        "listings_found": evidence["listings_found"],
        "asking_median": evidence.get("asking_median"),
        "live_channels": evidence.get("live_channels") or [],
        "best_channel": evidence.get("best_channel"),
        "searched_at": result.get("searched_at"),
    }
