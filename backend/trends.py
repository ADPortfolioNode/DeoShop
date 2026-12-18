"""Google Trends adapter — strategy pattern, honest free access.

Verified 2026-12-18: the unofficial trends.google.com explore
endpoint rate-limits (HTTP 429 from this machine). There is no
official free Google Trends API. So this adapter:
- parses interest-over-time data when it genuinely gets it,
- caches signals with a TTL so scoring never hammers Google,
- falls back gracefully to a no-trend score with honest status,
- never fakes trend data. SAMPLE signals are only ever labelled so.

Scoring reads the cache only; a live fetch happens only on an
explicit refresh, one attempt, and a 429 is a hard stop for that
refresh (status recorded, no retry loop).
"""

from __future__ import annotations

import json
import statistics
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from . import store

CACHE_TTL_HOURS = 24
EXPLORE_URL = "https://trends.google.com/trends/api/explore"


def unknown_signal(keyword: str, status: str, note: str) -> dict:
    return {
        "keyword": keyword,
        "source": "google_trends",
        "status": status,
        "direction": "unknown",
        "velocity_pct": None,
        "regional_interest": None,
        "peak_month": None,
        "seasonality": None,
        "sample": False,
        "fetched_at": None,
        "note": note,
    }


def signal_from_points(keyword: str, points: list[dict],
                       regional_interest: dict | None = None) -> dict:
    """Pure: interest-over-time points -> trend signal.

    Points are {"date": "YYYY-MM-DD", "value": 0-100}. Direction and
    velocity compare the late half against the early half; peak month
    is the calendar month with the highest average interest.
    """
    clean = [p for p in points if p.get("value") is not None]
    if len(clean) < 2:
        return unknown_signal(keyword, "unavailable",
                              "Not enough Google Trends points to read a trend.")
    clean.sort(key=lambda p: p.get("date", ""))
    half = len(clean) // 2
    early = statistics.mean(float(p["value"]) for p in clean[:half] or clean[:1])
    late = statistics.mean(float(p["value"]) for p in clean[half:])
    velocity = round((late - early) / early, 4) if early else None
    if velocity is None:
        direction = "unknown"
    elif velocity >= 0.10:
        direction = "rising"
    elif velocity <= -0.10:
        direction = "falling"
    else:
        direction = "flat"
    by_month: dict[int, list[float]] = {}
    for point in clean:
        try:
            month = int(str(point.get("date", ""))[5:7])
        except ValueError:
            continue
        by_month.setdefault(month, []).append(float(point["value"]))
    peak_month = None
    seasonality = None
    if by_month:
        peak_month = max(by_month, key=lambda m: statistics.mean(by_month[m]))
        names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                 "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        seasonality = f"Interest peaks around {names[peak_month - 1]}."
    return {
        "keyword": keyword,
        "source": "google_trends",
        "status": "ok",
        "direction": direction,
        "velocity_pct": velocity,
        "regional_interest": regional_interest,
        "peak_month": peak_month,
        "seasonality": seasonality,
        "sample": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "note": f"Google Trends interest is {direction} for '{keyword}'.",
    }


class GoogleTrendsProvider:
    """Unofficial explore-endpoint provider. One attempt per refresh."""

    name = "google_trends"

    def fetch(self, keyword: str, geo: str = "US-NY") -> dict:
        req = {
            "comparisonItem": [{"keyword": keyword, "geo": geo, "time": "today 12-m"}],
            "category": 0,
            "property": "",
        }
        url = EXPLORE_URL + "?" + urllib.parse.urlencode(
            {"hl": "en-US", "tz": "300", "req": json.dumps(req)}
        )
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                body = response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            # 429 = hard stop for this refresh; honest status, no retry.
            return unknown_signal(
                keyword, "rate_limited" if exc.code == 429 else "unavailable",
                f"Google Trends answered HTTP {exc.code} — no trend data used. "
                "Score falls back to recorded sales only.",
            )
        except Exception as exc:
            return unknown_signal(
                keyword, "unavailable",
                f"Google Trends could not be reached ({exc}) — no trend data used.",
            )
        # Explore returns widget tokens, not the series itself; without a
        # follow-up widget call there is no honest series to score on.
        if "TIMESERIES" not in body:
            return unknown_signal(
                keyword, "unavailable",
                "Google Trends explore answered without a usable series — "
                "no trend data used.",
            )
        return unknown_signal(
            keyword, "unavailable",
            "Google Trends series fetch is not wired past explore — no trend data used.",
        )


class TrendCache:
    """TTL cache on disk; scoring reads cache only, never the network."""

    def __init__(self, ttl_hours: int = CACHE_TTL_HOURS):
        self.ttl = timedelta(hours=ttl_hours)

    def _path(self):
        return store.data_dir() / "trends_cache.json"

    def _read(self) -> dict:
        path = self._path()
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text())
        except (ValueError, OSError):
            return {}

    def get(self, keyword: str) -> dict | None:
        entry = self._read().get(keyword.lower())
        if not entry:
            return None
        fetched = entry.get("fetched_at")
        if not fetched:
            return None
        try:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(fetched)
        except ValueError:
            return None
        return entry if age <= self.ttl else None

    def put(self, signal: dict) -> dict:
        cache = self._read()
        stored = {**signal, "fetched_at": signal.get("fetched_at")
                  or datetime.now(timezone.utc).isoformat()}
        cache[signal["keyword"].lower()] = stored
        path = self._path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache, indent=2))
        return stored


class TrendService:
    """Strategy seam: provider is swappable; tests inject fixtures."""

    def __init__(self, provider=None, cache: TrendCache | None = None):
        self.provider = provider or GoogleTrendsProvider()
        self.cache = cache or TrendCache()

    def cached_signal(self, keyword: str) -> dict:
        hit = self.cache.get(keyword)
        if hit:
            return hit
        return unknown_signal(
            keyword, "not_cached",
            "No Google Trends signal cached yet — score uses recorded sales only. "
            "Refresh trends to try a live fetch.",
        )

    def refresh(self, keyword: str) -> dict:
        signal = self.provider.fetch(keyword)
        return self.cache.put(signal)

    def status(self) -> dict:
        return {
            "source": "google_trends",
            "official_free_api": False,
            "access": "Unofficial explore endpoint; verified HTTP 429 rate-limit 2026-12-18.",
            "cache_ttl_hours": CACHE_TTL_HOURS,
            "fallback": "No trend data = neutral trend points, score from recorded sales only. Never faked.",
        }
