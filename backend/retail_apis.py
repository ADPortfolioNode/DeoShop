"""Free retail-items APIs + StainlessDeoism.biz autoload (Deo 2026-12-18).

"find free api for retail items and add stainlessdeoism.biz products
add products should autoload"

Free/keyless retail product APIs, verified live 2026-12-18:
- WooCommerce Store API — LIVE, keyless, public on any WooCommerce
  store: GET /wp-json/wc/store/v1/products. This is how
  stainlessdeoism.biz products autoload (53 products, photos, prices,
  verified 2026-12-18). No login, no password, no key.
- DummyJSON products — LIVE but SAMPLE data only (labelled sample).
- FakeStoreAPI — LIVE but SAMPLE data only (labelled sample).
- Open Food Facts — free/keyless in principle; at check time its
  search answered HTTP 503 with an account page. Honest status kept.
- UPCitemdb trial — HTTP 429 rate-limit at check time; real use
  needs a paid key. Honest status kept, never faked.

Autoload rules:
- Home asks the backend to autoload; the backend refetches at most
  every 6 hours unless Refresh is tapped (force).
- Upsert by stable id "sd-<store product id>": refresh updates
  title/price/photos/category/description from the store and never
  duplicates; your buy-in, negotiated price, notes and comps stay.
- A product that leaves the store is flagged, never silently deleted.
- Store unreachable = honest status, catalog left exactly as it was.
- Prices are the store's own asking prices. Your cost is not in the
  public feed, so buy-in starts at 0 and is labelled cost-unknown —
  set your real cost on the product and profit becomes exact.
"""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from . import store

SYNC_TTL_HOURS = 6
MAX_PAGES = 10
PER_PAGE = 100
USER_AGENT = "DeoShop/1.0 (+StainlessDeoism product autoload)"
SOURCE_LABEL = "StainlessDeoism.biz"

FREE_APIS = [
    {
        "key": "woocommerce_store",
        "label": "WooCommerce Store API",
        "access": "live",
        "badge": "LIVE — FREE, NO KEY",
        "note": ("Public product feed on any WooCommerce store "
                 "(/wp-json/wc/store/v1/products). This loads your "
                 "StainlessDeoism.biz products automatically — "
                 "verified live 2026-12-18, no login needed."),
        "url": "https://stainlessdeoism.biz/wp-json/wc/store/v1/products",
    },
    {
        "key": "dummyjson",
        "label": "DummyJSON products",
        "access": "sample",
        "badge": "SAMPLE DATA ONLY",
        "note": ("Free and keyless, but the products are made-up "
                 "samples for testing — never loaded as real stock."),
        "url": "https://dummyjson.com/products",
    },
    {
        "key": "fakestoreapi",
        "label": "FakeStoreAPI",
        "access": "sample",
        "badge": "SAMPLE DATA ONLY",
        "note": ("Free and keyless, but sample products only — "
                 "never loaded as real stock."),
        "url": "https://fakestoreapi.com/products",
    },
    {
        "key": "open_food_facts",
        "label": "Open Food Facts",
        "access": "blocked",
        "badge": "NOT ANSWERING",
        "note": ("Free grocery product database. At check time "
                 "(2026-12-18) its search answered HTTP 503 with an "
                 "account page, so nothing is loaded from it."),
        "url": "https://world.openfoodfacts.org",
    },
    {
        "key": "upcitemdb",
        "label": "UPCitemdb (barcode lookup)",
        "access": "needs_key",
        "badge": "NEEDS API KEY",
        "note": ("Barcode-to-product lookup. The free trial answered "
                 "HTTP 429 rate-limit at check time (2026-12-18); "
                 "real use needs a key. No price is guessed."),
        "url": "https://www.upcitemdb.com",
    },
]


def free_apis() -> list[dict]:
    return [dict(a) for a in FREE_APIS]


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _money_minor(value, minor_unit) -> float | None:
    try:
        return round(int(value) / (10 ** int(minor_unit or 2)), 2)
    except (TypeError, ValueError):
        return None


def map_woo_product(p: dict) -> dict:
    """One WooCommerce Store API product -> DeoShop catalog item."""
    prices = p.get("prices") or {}
    minor = prices.get("currency_minor_unit", 2)
    price = _money_minor(prices.get("price"), minor)
    price_range = prices.get("price_range") or {}
    low = _money_minor(price_range.get("min_amount"), minor)
    high = _money_minor(price_range.get("max_amount"), minor)
    categories = [html.unescape(c.get("name", ""))
                  for c in p.get("categories") or [] if c.get("name")]
    tags = [html.unescape(t.get("name", ""))
            for t in p.get("tags") or [] if t.get("name")]
    photos = [i["src"] for i in p.get("images") or [] if i.get("src")]
    description = _strip_html(p.get("short_description") or "") or \
        _strip_html(p.get("description") or "")
    return {
        "id": f"sd-{p['id']}",
        "title": html.unescape(p.get("name", "")).strip(),
        "photos": photos,
        "condition": "New — your store product",
        "category": categories[0] if categories else "StainlessDeoism",
        "location": "StainlessDeoism.biz (online)",
        "source": SOURCE_LABEL,
        "buy_in": 0,
        "requested_price": low if low is not None else price,
        "market_max": high,
        "comps": [],
        "negotiated_price": None,
        "estimated_days_to_return": None,
        "notes": ("Loaded automatically from your store. The public "
                  "store feed shows your selling price, not your "
                  "cost — set your real cost as buy-in and profit "
                  "becomes exact."),
        "description": description[:600],
        "tags": tags + ["stainlessdeoism"],
        "meta": {
            "source_system": "stainlessdeoism",
            "store_product_id": p["id"],
            "store_url": p.get("permalink", ""),
            "store_price_low": low if low is not None else price,
            "store_price_high": high,
            "in_stock": bool(p.get("is_in_stock")),
            "cost_known": False,
            "store_status": "in_store",
        },
        "seed": False,
    }


def _fetch_json(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_store_products(store_url: str, fetcher=None) -> list[dict]:
    """All products from a WooCommerce store's public Store API.

    One attempt per page, paginated, capped. Raises on failure —
    the caller records honest status and leaves the catalog alone.
    """
    fetcher = fetcher or _fetch_json
    base = store_url.rstrip("/")
    products: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        url = (f"{base}/wp-json/wc/store/v1/products"
               f"?per_page={PER_PAGE}&page={page}")
        batch = fetcher(url)
        if not isinstance(batch, list):
            raise ValueError("store feed did not return a product list")
        products.extend(batch)
        if len(batch) < PER_PAGE:
            break
    return products


def _sync_path():
    return store.data_dir() / "stainless_sync.json"


def _read_sync() -> dict:
    path = _sync_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except (ValueError, OSError):
        return {}


def _write_sync(record: dict) -> None:
    path = _sync_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2))


def _stainless_items(items: list[dict]) -> list[dict]:
    return [i for i in items
            if (i.get("meta") or {}).get("source_system") == "stainlessdeoism"]


def status() -> dict:
    cfg = store.get_config().get("stainless", {})
    sync = _read_sync()
    items = store.list_items()
    loaded = _stainless_items(items)
    return {
        "store_url": cfg.get("store_url", "https://stainlessdeoism.biz"),
        "autoload": bool(cfg.get("autoload", True)),
        "products_in_catalog": len(loaded),
        "last_sync_at": sync.get("last_sync_at"),
        "last_status": sync.get("status", "never"),
        "last_counts": sync.get("counts"),
        "last_error": sync.get("error"),
        "note": ("Your StainlessDeoism.biz products load automatically "
                 "from the store's public product feed — photos and "
                 "prices included, no login or password. Refresh "
                 "updates them in place, never duplicates."),
        "free_apis": free_apis(),
    }


# Fields the store owns on refresh; everything else (buy-in,
# negotiated price, notes, comps, days) is Deo's and stays.
_STORE_FIELDS = ("title", "photos", "condition", "category", "location",
                 "source", "requested_price", "market_max", "description",
                 "tags")


def autoload(force: bool = False, fetcher=None) -> dict:
    """Load/refresh StainlessDeoism products into the catalog.

    Cached: without force, a sync younger than SYNC_TTL_HOURS is
    reported as-is and the store is not called again.
    """
    cfg = store.get_config().get("stainless", {})
    store_url = cfg.get("store_url", "https://stainlessdeoism.biz")
    if not cfg.get("autoload", True) and not force:
        return {**status(), "fetched": False,
                "plain": "Autoload is off in Config — your store "
                         "products were not loaded."}
    sync = _read_sync()
    last = sync.get("last_sync_at")
    if not force and last:
        try:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(last)
            if age < timedelta(hours=SYNC_TTL_HOURS):
                return {**status(), "fetched": False,
                        "plain": "Your store products are already "
                                 "loaded and fresh — tap Refresh to "
                                 "check the store again."}
        except ValueError:
            pass
    try:
        raw = fetch_store_products(store_url, fetcher=fetcher)
    except Exception as exc:  # honest status, catalog untouched
        record = {"last_sync_at": datetime.now(timezone.utc).isoformat(),
                  "status": "unreachable", "counts": None,
                  "error": f"{type(exc).__name__}: {exc}"}
        _write_sync(record)
        return {**status(), "fetched": True,
                "plain": "Your store could not be reached just now, "
                         "so nothing changed. Products already loaded "
                         "stay as they are — tap Refresh to try again."}
    mapped = [map_woo_product(p) for p in raw if p.get("id") and p.get("name")]
    items = store.list_items()
    by_id = {i.get("id"): i for i in items}
    added = updated = unchanged = 0
    seen_ids = set()
    for fresh in mapped:
        seen_ids.add(fresh["id"])
        existing = by_id.get(fresh["id"])
        if existing is None:
            fresh["created_at"] = datetime.now(timezone.utc).isoformat()
            items.append(fresh)
            by_id[fresh["id"]] = fresh
            added += 1
            continue
        changed = any(existing.get(f) != fresh.get(f) for f in _STORE_FIELDS)
        for f in _STORE_FIELDS:
            existing[f] = fresh[f]
        kept = {k: v for k, v in (existing.get("meta") or {}).items()
                if k in ("printful", "cost_known") and v}
        existing["meta"] = {**(existing.get("meta") or {}), **fresh["meta"], **kept}
        if changed:
            updated += 1
        else:
            unchanged += 1
    missing = 0
    for item in _stainless_items(items):
        if item["id"] not in seen_ids:
            item.setdefault("meta", {})["store_status"] = "not_in_store"
            missing += 1
    store.save_items(items)
    counts = {"store_products": len(mapped), "added": added,
              "updated": updated, "unchanged": unchanged,
              "not_in_store": missing}
    _write_sync({"last_sync_at": datetime.now(timezone.utc).isoformat(),
                 "status": "ok", "counts": counts, "error": None})
    return {**status(), "fetched": True, "counts": counts,
            "plain": (f"{len(mapped)} products from StainlessDeoism.biz "
                      f"are in your shop ({added} new, {updated} "
                      f"updated). Prices and photos come from your "
                      f"store — set your cost on a product and its "
                      f"profit becomes exact.")}
