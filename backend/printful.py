"""Printful vendor costs for Deo's products (Deo 2026-12-21).

"My vendor for my products in shop is printful.com. Find the costs
for my items. That's my buy in per item. Correction 2026-12-22: cost is the Printful.com price; wholesale = cost + $5 negotiation room."

Honest access model, verified against Printful API docs 2026-12-21:
- Catalog API is public/unauthenticated (30 req/min): blank variant
  `price` is Printful's base cost for that exact size/color variant.
- Which blank variant each of Deo's 53 store products uses is NOT in
  the public WooCommerce feed and cannot be guessed from a title.
  That mapping lives in his Printful store sync products
  (GET /store/products, sync_variants[].variant_id + retail_price)
  and needs his private API token (Developer Portal) in local .env
  as PRINTFUL_API_TOKEN (plus PRINTFUL_STORE_ID for account tokens).
  Token never enters the repo, chat, or logs.
- Cost per item = Printful.com price (base variant cost). Variant
  costs can differ by size: cost recorded is the HIGHEST variant
  (conservative margin), low/high shown. Wholesale = cost + $5
  negotiation room; StainlessDeoism sale price is keystoned.
- No token = NEEDS TOKEN badge, costs stay unknown, margin never
  guessed. Manual fallback: Deo records the Printful price he
  sees in his dashboard; cost = that Printful.com price, labelled manual.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

from . import store

API_BASE = "https://api.printful.com"
CUSTOMIZATION_FEE = 0.00  # correction 2026-12-22: cost = Printful.com price; $5 is wholesale negotiation room, not cost
NEGOTIATION_ROOM = 5.00
USER_AGENT = "DeoShop/1.0 (+Printful vendor cost sync)"
TIMEOUT = 20


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _token(env=None):
    env = os.environ if env is None else env
    return (env.get("PRINTFUL_API_TOKEN") or "").strip()


def _store_id(env=None):
    env = os.environ if env is None else env
    return (env.get("PRINTFUL_STORE_ID") or "").strip()


def is_deo_product(item):
    meta = item.get("meta") or {}
    return (meta.get("source_system") == "stainlessdeoism"
            or "stainlessdeoism" in str(item.get("source", "")).lower())


def cost_breakdown(item):
    """Recorded Printful cost for one item, or honest unknown."""
    meta = item.get("meta") or {}
    pf = meta.get("printful") or {}
    base_low, base_high = _num(pf.get("base_cost_low")), _num(pf.get("base_cost_high"))
    fee = _num(pf.get("customization_fee"))
    fee = CUSTOMIZATION_FEE if fee is None else fee
    buy_in = _num(item.get("buy_in"))
    known = bool(buy_in and buy_in > 0)
    return {
        "vendor": "Printful",
        "cost_known": known,
        "source": pf.get("source") if known else None,  # api | manual | recorded
        "base_cost_low": base_low,
        "base_cost_high": base_high,
        "customization_fee": 0,
        "negotiation_room": NEGOTIATION_ROOM,
        "wholesale_price": round(buy_in + NEGOTIATION_ROOM, 2) if known else None,
        "buy_in_low": round(base_low, 2) if base_low is not None else None,
        "buy_in_high": round(base_high, 2) if base_high is not None else None,
        "buy_in": buy_in if known else None,
        "variant_count": pf.get("variant_count"),
        "sync_product_id": pf.get("sync_product_id"),
        "synced_at": pf.get("synced_at"),
        "badge": ("PRINTFUL COST SYNCED" if pf.get("source") == "api" and known
                  else "PRINTFUL COST RECORDED BY HAND" if known
                  else "NEEDS TOKEN — cost unknown, not guessed"),
        "note": ("Cost = Printful.com price; wholesale = cost + $5 negotiation room; "
                 "recorded cost uses the highest-price variant so margin "
                 "is never overstated." if known else
                 "Exact variant cost needs Deo's Printful token sync or a "
                 "Printful price recorded by hand from his dashboard. "
                 "Title alone never guesses the blank."),
    }


def status(items=None, env=None):
    items = store.list_items() if items is None else items
    deo = [i for i in items if is_deo_product(i)]
    known = [i for i in deo if cost_breakdown(i)["cost_known"]]
    has_token = bool(_token(env))
    return {
        "vendor": "Printful",
        "badge": "READY TO SYNC" if has_token else "NEEDS TOKEN",
        "token_configured": has_token,
        "store_id_configured": bool(_store_id(env)),
        "customization_fee": 0, "negotiation_room": NEGOTIATION_ROOM,
        "counts": {"deo_products": len(deo), "cost_known": len(known),
                   "cost_unknown": len(deo) - len(known)},
        "plain": ("Printful token is set — tap Sync Printful costs and each "
                  "matched product gets cost = Printful.com price; wholesale = cost + $5."
                  if has_token else
                  "No Printful token yet, so exact costs stay unknown — "
                  "never guessed from titles. Create a private token in "
                  "Printful Developer Portal, put PRINTFUL_API_TOKEN in "
                  "DeoShop's local .env (never in chat/repo), restart, "
                  "then Sync Printful costs. Or record a product's "
                  "Printful price by hand below; that is the cost."),
        "endpoints": {
            "catalog_public": f"{API_BASE}/products (blank variant price = base cost)",
            "store_sync_products": f"{API_BASE}/store/products (needs token: variant mapping)",
        },
    }


def _fetch(path, token="", store_id="", fetcher=None):
    url = API_BASE + path
    if fetcher is not None:
        return fetcher(url, token)
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if store_id:
        headers["X-PF-Store-Id"] = store_id
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 vendor API
        return json.loads(resp.read().decode("utf-8"))


def _result(payload):
    if isinstance(payload, dict):
        return payload.get("result", payload)
    return payload


def catalog_variant_cost(variant_id, fetcher=None):
    """Public catalog: exact blank variant base cost, or None."""
    data = _result(_fetch(f"/products/variant/{variant_id}", fetcher=fetcher))
    variant = (data or {}).get("variant") or data or {}
    return _num(variant.get("price"))


def _norm(title):
    return re.sub(r"[^a-z0-9]+", " ", str(title or "").lower()).strip()


def sync_costs(items=None, env=None, fetcher=None, save=True):
    """Match Printful sync products to Deo items; set buy-in.

    Exact normalized-name match only (or external_id == store product
    id). Ambiguous/unmatched products are reported, never forced.
    Without a token nothing is fetched and nothing changes.
    """
    items = store.list_items() if items is None else items
    deo = [i for i in items if is_deo_product(i)]
    token = _token(env)
    if not token:
        return {**status(items, env), "fetched": False, "matched": 0,
                "unmatched_printful": [], "unmatched_items": len(deo)}
    store_id = _store_id(env)
    listing = _result(_fetch("/store/products?limit=100", token, store_id, fetcher)) or []
    by_name, by_external = {}, {}
    for item in deo:
        by_name.setdefault(_norm(item.get("title")), []).append(item)
        sid = (item.get("meta") or {}).get("store_product_id")
        if sid is not None:
            by_external[str(sid)] = item
    matched, unmatched = 0, []
    now = datetime.now(timezone.utc).isoformat()
    for entry in listing:
        detail = _result(_fetch(f"/store/products/{entry.get('id')}",
                                 token, store_id, fetcher)) or {}
        sync_product = detail.get("sync_product") or entry
        variants = detail.get("sync_variants") or []
        item = by_external.get(str(sync_product.get("external_id") or ""))
        if item is None:
            hits = by_name.get(_norm(sync_product.get("name")), [])
            item = hits[0] if len(hits) == 1 else None
        costs = []
        for v in variants:
            if v.get("variant_id") is not None:
                c = catalog_variant_cost(v["variant_id"], fetcher=fetcher)
                if c is not None:
                    costs.append(c)
        if item is None or not costs:
            unmatched.append({"name": sync_product.get("name"),
                              "reason": "no exact DeoShop product match" if item is None
                                        else "no catalog variant cost returned"})
            continue
        base_low, base_high = min(costs), max(costs)
        item["buy_in"] = round(base_high, 2)  # cost = Printful.com price (highest variant)
        meta = item.setdefault("meta", {})
        meta["cost_known"] = True
        meta["printful"] = {
            "source": "api", "sync_product_id": sync_product.get("id"),
            "variant_count": len(costs),
            "base_cost_low": round(base_low, 2),
            "base_cost_high": round(base_high, 2),
            "customization_fee": 0, "negotiation_room": NEGOTIATION_ROOM, "synced_at": now,
        }
        matched += 1
    if save:
        store.save_items(items)
    known = sum(1 for i in deo if cost_breakdown(i)["cost_known"])
    return {**status(items, env), "fetched": True, "matched": matched,
            "unmatched_printful": unmatched,
            "unmatched_items": len(deo) - known,
            "plain": (f"Printful costs synced for {matched} product(s): "
                      f"cost = Printful.com price; wholesale = cost + $5 negotiation room. "
                      f"{len(deo) - known} product(s) still cost-unknown "
                      f"— listed, never guessed.")}


def record_manual_base_cost(item, base_cost):
    """Deo records the Printful.com price; that price is the cost."""
    base = _num(base_cost)
    if base is None or base <= 0:
        raise ValueError("Printful base cost must be above $0")
    item["buy_in"] = round(base, 2)  # cost = Printful.com price
    meta = item.setdefault("meta", {})
    meta["cost_known"] = True
    meta["printful"] = {
        "source": "manual", "variant_count": 1,
        "base_cost_low": round(base, 2), "base_cost_high": round(base, 2),
        "customization_fee": 0, "negotiation_room": NEGOTIATION_ROOM,
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
    return cost_breakdown(item)
