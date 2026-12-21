"""Government auction purchase side (Deo 2026-12-20).

GovAuctions.app / GSA surplus listings in Find items: search live
lots, sold-price comps, DeoShop flip scoring (likely keep), a plain
bid ceiling, source links, Google Trends cardinal signal.

Honest access (verified developers page 2026-12-20): listings are
free and do not use valuation calls; comps/flip-score are valuation
calls needing a free API key (100/month). Without
GOVAUCTIONS_API_KEY in .env, listings are attempted keyless and
comps are labelled needs-key — never guessed. No bidding automation:
Deo bids by hand at the source link.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

API_BASE = "https://govauctions.app/api/v1"
DEVELOPERS_URL = "https://govauctions.app/developers"
# Bid ceiling rule, plain: keep at least this share of resale after
# fees, or walk away.
TARGET_KEEP_SHARE = 0.30


def _num(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _rows(payload) -> list[dict]:
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    if isinstance(payload, dict):
        for key in ("data", "listings", "items", "results", "lots"):
            if isinstance(payload.get(key), list):
                return [r for r in payload[key] if isinstance(r, dict)]
    return []


def normalize_lot(row: dict) -> dict:
    bid = _num(row.get("current_bid", row.get("currentBid",
               row.get("price", row.get("bid")))))
    return {
        "id": str(row.get("id") or row.get("lot_id") or ""),
        "title": row.get("title") or row.get("name") or "Government surplus lot",
        "category": row.get("category") or "",
        "current_bid": bid,
        "buyers_premium_pct": _num(row.get("buyers_premium_pct",
                                   row.get("buyersPremiumPct"))),
        "location": row.get("location") or row.get("city") or "",
        "state": row.get("state") or "",
        "ends_at": row.get("ends_at") or row.get("end_date")
                   or row.get("closes_at") or "",
        "seller": row.get("seller") or "GSA Auctions",
        "source_url": row.get("source_url") or row.get("sourceUrl")
                      or row.get("url") or DEVELOPERS_URL,
        "page_url": row.get("page_url") or row.get("pageUrl") or "",
    }


def normalize_comps(payload) -> dict | None:
    """Sold-price range p25/median/p75, or None when no range came back."""
    if not isinstance(payload, dict):
        return None
    rng = payload.get("range") or (payload.get("data") or {}).get("range") or {}
    median = _num(rng.get("median"))
    if median is None:
        return None
    return {
        "p25": _num(rng.get("p25")),
        "median": median,
        "p75": _num(rng.get("p75")),
        "count": rng.get("count") or payload.get("count"),
        "confidence": rng.get("confidence") or payload.get("confidence"),
        "scope": payload.get("scope") or rng.get("scope") or "",
    }


def score_lot(lot: dict, comps: dict | None, fee_rate: float = 0.10,
              trend_signal: dict | None = None) -> dict:
    """Flip scoring for a purchase lot: likely keep + bid ceiling.

    Resale estimate is the sold-comp median (real sold prices, not
    asking). Ceiling = resale after fees minus target keep share.
    No comps = no ceiling invented; score says so plainly.
    """
    out = dict(lot)
    bid = lot.get("current_bid")
    premium = (lot.get("buyers_premium_pct") or 0) / 100
    effective_bid = round(bid * (1 + premium), 2) if bid is not None else None
    out["effective_bid"] = effective_bid
    trend = trend_signal or {}
    out["trend_cardinal"] = {
        "direction": trend.get("direction", "unknown"),
        "velocity_pct": trend.get("velocity_pct"),
        "region": "US-NY",
        "timeframe": "today 12-m",
        "status": trend.get("status", "not_cached"),
        "note": trend.get("note", "Google Trends: no usable signal — neutral."),
        "explore_url": "https://trends.google.com/trends/explore?geo=US-NY&q="
                       + urllib.parse.quote(lot.get("title", "")),
    }
    if not comps or comps.get("median") is None:
        out.update({
            "resale_estimate": None, "likely_keep": None,
            "bid_ceiling": None, "flip_score": None,
            "verdict": "No sold comps yet — no bid ceiling guessed. "
                       "Check the lot by hand before bidding.",
        })
        return out
    resale = comps["median"]
    ceiling = round(resale * (1 - fee_rate - TARGET_KEEP_SHARE), 2)
    likely_keep = (round(resale * (1 - fee_rate) - effective_bid, 2)
                   if effective_bid is not None else None)
    # 0-100: discount under ceiling is the main signal; trend cardinal
    # nudges, comps confidence nudges. Plain, bounded.
    if effective_bid is None or ceiling <= 0:
        score = 50
    else:
        score = round(max(0, min(100, 50 + (ceiling - effective_bid)
                                 / ceiling * 50)))
    direction = trend.get("direction")
    if direction == "rising":
        score = min(100, score + 5)
    elif direction == "falling":
        score = max(0, score - 5)
    if str(comps.get("confidence") or "").lower() in ("high", "strong"):
        score = min(100, score + 5)
    out.update({
        "resale_estimate": resale,
        "likely_keep": likely_keep,
        "bid_ceiling": ceiling,
        "flip_score": score,
        "verdict": (
            f"Bid ceiling ${ceiling:,.2f} — above that likely keep falls "
            f"under {int(TARGET_KEEP_SHARE * 100)}% of resale after fees. "
            + ("Current bid is under ceiling." if effective_bid is not None
               and effective_bid <= ceiling else
               "Current bid is over ceiling — walk away or wait.")
        ),
    })
    return out


class GovAuctionsService:
    """Strategy seam: fetcher injectable for tests, key from env only."""

    def __init__(self, fetcher=None, api_key: str | None = None):
        self._fetcher = fetcher
        self._api_key = api_key

    @property
    def api_key(self) -> str:
        if self._api_key is not None:
            return self._api_key
        return os.environ.get("GOVAUCTIONS_API_KEY", "").strip()

    def status(self) -> dict:
        return {
            "source": "govauctions_gsa",
            "label": "Government auctions — GovAuctions / GSA surplus",
            "listings": ("Live GSA lots wired (free key in .env)." if self.api_key else "Live GSA lots need the same free GovAuctions API key: set GOVAUCTIONS_API_KEY in .env."),
            "comps": ("Sold-price comps wired (free key in .env)."
                      if self.api_key else
                      "Sold comps need a free GovAuctions API key: "
                      "set GOVAUCTIONS_API_KEY in .env (100 free/month)."),
            "key_configured": bool(self.api_key),
            "bidding": "No bidding automation — bid by hand at the source link.",
            "developers_url": DEVELOPERS_URL,
        }

    def _get(self, path: str, params: dict) -> dict:
        if self._fetcher is not None:
            return self._fetcher(path, params)
        url = API_BASE + path + "?" + urllib.parse.urlencode(
            {k: v for k, v in params.items() if v not in (None, "")})
        headers = {"User-Agent": "DeoShop/1.0"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=12) as response:
            return json.loads(response.read().decode("utf-8", "replace"))

    def search(self, query: str, state: str = "", zip_code: str = "",
               radius_miles: int | None = None, max_bid: float | None = None,
               fee_rate: float = 0.10, trend_signal: dict | None = None) -> dict:
        params = {"country": "US", "q": query, "limit": 25,
                  "state": state or None, "zip": zip_code or None,
                  "radiusMiles": radius_miles}
        try:
            payload = self._get("/listings", params)
            lots = [normalize_lot(r) for r in _rows(payload)]
            listings_status = "live"
        except urllib.error.HTTPError as exc:
            lots, listings_status = [], (
                "needs_key" if exc.code in (401, 403) else f"http_{exc.code}")
        except Exception:
            lots, listings_status = [], "unavailable"
        if max_bid is not None:
            lots = [l for l in lots if l["current_bid"] is None
                    or l["current_bid"] <= max_bid]
        comps = None
        comps_status = "needs_key"
        if self.api_key:
            try:
                comps = normalize_comps(self._get(
                    "/comps", {"q": query, "state": state or None,
                               "country": "US"}))
                comps_status = "live" if comps else "no_comps"
            except Exception:
                comps_status = "unavailable"
        scored = [score_lot(l, comps, fee_rate, trend_signal) for l in lots]
        scored.sort(key=lambda l: (l["flip_score"] is None,
                                   -(l["flip_score"] or 0)))
        return {
            "query": query,
            "listings_status": listings_status,
            "comps_status": comps_status,
            "comps": comps,
            "lots": scored,
            "count": len(scored),
            "note": ("Government surplus purchase side: bid ceiling keeps "
                     f"{int(TARGET_KEEP_SHARE * 100)}% of resale after fees. "
                     "Inspect, factor transport/pickup, bid by hand at the "
                     "source link — DeoShop never bids for you."),
            "developers_url": DEVELOPERS_URL,
        }
