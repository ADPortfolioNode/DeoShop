"""Free online APIs for the flip dashboard — verified live 2026-12-18.

Keyless and wired (no key, no signup):
- OpenStreetMap Nominatim: address -> map point. Limit ~1 request/sec,
  attribution required. Verified 200.
- US Census Geocoder: address -> map point + census geography.
  Keyless. Verified 200.
- NYC Open Data (Socrata): PLUTO lot/building facts and ACRIS recorded
  documents. Keyless at low volume (~1,000 requests/hour shared pool;
  a free app token raises it). Verified 200 for both datasets.

Free tier, key needed (honest status, not wired until Deo adds a key
to his local .env — keys never live in the repo):
- RentCast API: 50 free requests/month Developer plan, then paid.
  Value + rent estimates and listings nationwide. Env: RENTCAST_API_KEY.
- HUD Fair Market Rents: free token. Env: HUD_API_TOKEN (401 without).
- FRED mortgage rates: free key. Env: FRED_API_KEY (400 without).
- Census ACS income/rent/value: now answers "Missing Key" without a
  free Census key. Env: CENSUS_API_KEY.

Every call fails honestly: a lookup returns what each source said,
including "no match" or the error — never invented property facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request

USER_AGENT = "DeoShop-flip-dashboard/1.0 (personal use)"
TIMEOUT = 12

API_CATALOG = [
    {
        "name": "OpenStreetMap Nominatim",
        "gives": "Address to map point",
        "cost": "Free, no key",
        "limit": "About 1 request per second; show attribution",
        "env_key": None,
        "verified": "2026-12-18 live, HTTP 200",
    },
    {
        "name": "US Census Geocoder",
        "gives": "Address to map point and census area",
        "cost": "Free, no key",
        "limit": "Fair use",
        "env_key": None,
        "verified": "2026-12-18 live, HTTP 200",
    },
    {
        "name": "NYC Open Data — PLUTO",
        "gives": "NYC lot size, year built, assessed value, zoning",
        "cost": "Free, no key",
        "limit": "Shared pool about 1,000 requests/hour without a token",
        "env_key": None,
        "verified": "2026-12-18 live, HTTP 200",
    },
    {
        "name": "NYC Open Data — ACRIS",
        "gives": "NYC recorded sales and mortgages (document amounts)",
        "cost": "Free, no key",
        "limit": "Shared pool about 1,000 requests/hour without a token",
        "env_key": None,
        "verified": "2026-12-18 live, HTTP 200",
    },
    {
        "name": "RentCast",
        "gives": "Value estimate, rent estimate, listings nationwide",
        "cost": "Free tier: 50 requests/month, then paid",
        "limit": "50 free requests/month on Developer plan",
        "env_key": "RENTCAST_API_KEY",
        "verified": "Pricing checked 2026-12-18; needs Deo's free key to call",
    },
    {
        "name": "HUD Fair Market Rents",
        "gives": "Government rent benchmarks by area",
        "cost": "Free with token",
        "limit": "Token required (401 without, verified 2026-12-18)",
        "env_key": "HUD_API_TOKEN",
        "verified": "2026-12-18 live: 401 without token, as documented",
    },
    {
        "name": "FRED (Federal Reserve)",
        "gives": "Mortgage rates and housing series",
        "cost": "Free with key",
        "limit": "Key required (400 without, verified 2026-12-18)",
        "env_key": "FRED_API_KEY",
        "verified": "2026-12-18 live: 400 without key, as documented",
    },
    {
        "name": "Census ACS",
        "gives": "Area median rent, home value, income",
        "cost": "Free with key",
        "limit": "Key required (Missing Key page without, verified 2026-12-18)",
        "env_key": "CENSUS_API_KEY",
        "verified": "2026-12-18 live: Missing Key without a key",
    },
]


def api_status() -> list[dict]:
    """Catalog with honest ready / key-needed status. Key values never leave."""
    out = []
    for api in API_CATALOG:
        env = api["env_key"]
        ready = env is None or bool(os.environ.get(env))
        out.append({
            **api,
            "ready": ready,
            "status": "Ready — free, no key" if env is None else (
                "Ready — key found in local .env" if ready
                else f"Needs your free key in local .env ({env})"
            ),
        })
    return out


def _get_json(url: str, fetch=None):
    if fetch is not None:
        return fetch(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def lookup_address(address: str, fetch=None) -> dict:
    """Free keyless lookup: map point + NYC facts when the address is NYC.

    Each source reports separately; a failure in one never hides the
    others, and nothing is filled in by guessing.
    """
    result = {"address": address, "sources": {}}
    q = urllib.parse.quote(address)

    try:
        hits = _get_json(
            f"https://nominatim.openstreetmap.org/search?q={q}&format=json&limit=1",
            fetch,
        )
        if hits:
            h = hits[0]
            result["sources"]["nominatim"] = {
                "status": "found",
                "display_name": h.get("display_name"),
                "lat": h.get("lat"),
                "lon": h.get("lon"),
                "attribution": "© OpenStreetMap contributors",
            }
        else:
            result["sources"]["nominatim"] = {"status": "no match"}
    except Exception as exc:  # honest failure, named
        result["sources"]["nominatim"] = {"status": "error", "error": str(exc)}

    try:
        data = _get_json(
            "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
            f"?address={q}&benchmark=Public_AR_Current&format=json",
            fetch,
        )
        matches = (data.get("result") or {}).get("addressMatches") or []
        if matches:
            m = matches[0]
            result["sources"]["census_geocoder"] = {
                "status": "found",
                "matched_address": m.get("matchedAddress"),
                "lat": (m.get("coordinates") or {}).get("y"),
                "lon": (m.get("coordinates") or {}).get("x"),
                "zip": (m.get("addressComponents") or {}).get("zip"),
            }
        else:
            result["sources"]["census_geocoder"] = {"status": "no match"}
    except Exception as exc:
        result["sources"]["census_geocoder"] = {"status": "error", "error": str(exc)}

    # NYC PLUTO: only meaningful for NYC addresses; search by street text.
    # PLUTO stores "89-19 187 PLACE" style; prefix on house number +
    # street number/name matches where the full typed form does not.
    tokens = [
        re.sub(r"^(\d+)(ST|ND|RD|TH)$", r"\1", t)
        for t in address.split(",")[0].strip().upper().split()
    ]
    prefix = " ".join(tokens[:2]).replace("'", "''")
    try:
        where = urllib.parse.quote(f"upper(address) like '{prefix}%'")
        rows = _get_json(
            "https://data.cityofnewyork.us/resource/64uk-42ks.json"
            f"?$limit=5&$where={where}"
            "&$select=address,borough,zipcode,lotarea,bldgarea,yearbuilt,assesstot,landuse,zonedist1",
            fetch,
        )
        result["sources"]["nyc_pluto"] = {
            "status": "found" if rows else "no match (NYC addresses only)",
            "rows": rows[:5],
        }
    except Exception as exc:
        result["sources"]["nyc_pluto"] = {"status": "error", "error": str(exc)}

    result["note"] = (
        "Free keyless sources only. Value and rent estimates need a free "
        "RentCast key in your local .env — until then, enter buyer price "
        "and rent from your own research; the dashboard does the math."
    )
    return result
