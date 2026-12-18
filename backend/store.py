"""DeoShop JSON store.

V1 persistence is plain JSON files under the data dir (default: the
repo's data/ folder, overridable with DEOSHOP_DATA_DIR — tests use a
fresh temp dir per run). No database server for V1.

Files: config.json, items.json, buyer_searches.json, buyers.json.
First run seeds from data/seed/ when a file is missing; existing files
are never overwritten by a boot.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from . import pricing

DEFAULT_CONFIG = {
    "sources": {
        "facebook_marketplace": True,
        "craigslist": True,
        "ebay": True,
        "google_shopping": True,
    },
    # Marketplace fee assumption, editable in Config. Profit is
    # sale price - buy-in - (fee_rate * sale price).
    "fee_rate": 0.10,
    "seller": {
        "name": "Anthony Dickerson",
        "contact": "deoism@gmail.com",
        "linkedin": "https://www.linkedin.com/in/anthony-d-aidev",
        "github": "https://github.com/ADPortfolioNode",
        "website": "https://stainlessdeoism.biz",
    },
}

FILES = ("config.json", "items.json", "buyer_searches.json", "buyers.json")


def data_dir() -> Path:
    return Path(os.environ.get("DEOSHOP_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))


def _path(name: str) -> Path:
    return data_dir() / name


def _read(name: str, default):
    p = _path(name)
    if not p.exists():
        seed = data_dir() / "seed" / name
        if seed.exists():
            return json.loads(seed.read_text())
        return default
    return json.loads(p.read_text())


def _write(name: str, value) -> None:
    d = data_dir()
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / (name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2))
    tmp.replace(d / name)


def get_config() -> dict:
    cfg = _read("config.json", None)
    if cfg is None:
        return json.loads(json.dumps(DEFAULT_CONFIG))
    # Fill any missing keys so an old config never breaks a new read.
    merged = json.loads(json.dumps(DEFAULT_CONFIG))
    merged.update(cfg)
    merged["sources"] = {**DEFAULT_CONFIG["sources"], **cfg.get("sources", {})}
    merged["seller"] = {**DEFAULT_CONFIG["seller"], **cfg.get("seller", {})}
    return merged


def save_config(cfg: dict) -> dict:
    _write("config.json", cfg)
    return cfg


def list_items() -> list[dict]:
    return _read("items.json", [])


def save_items(items: list[dict]) -> None:
    _write("items.json", items)


def get_item(item_id: str) -> dict | None:
    for item in list_items():
        if item.get("id") == item_id:
            return item
    return None


def enrich(item: dict, fee_rate: float) -> dict:
    """Attach the computed pricing fields to one stored item. The stored
    record is never rewritten with computed values — enrichment happens
    on read, so the rule can change without migrating data."""
    out = dict(item)
    sale = pricing.sale_price(item.get("requested_price"), item.get("market_max"))
    eff = pricing.effective_price(item, sale)
    prof = pricing.profit(eff, item.get("buy_in") or 0, fee_rate)
    out["sale_price"] = sale
    out["effective_price"] = eff
    out["fees"] = pricing.fees_for(eff, fee_rate) if eff is not None else None
    out["profit"] = prof
    out["roi"] = pricing.roi(prof, item.get("buy_in") or 0)
    out["roi_label"] = pricing.roi_label(item.get("buy_in") or 0)
    out["gate"] = pricing.gate_status(item.get("buy_in") or 0, prof)
    return out


def list_enriched() -> list[dict]:
    fee_rate = get_config().get("fee_rate", 0.10)
    return [enrich(item, fee_rate) for item in list_items()]


def add_item(data: dict) -> dict:
    items = list_items()
    item = dict(data)
    item["id"] = str(uuid.uuid4())[:8]
    item.setdefault("photos", [])
    item.setdefault("comps", [])
    item.setdefault("buy_in", 0)
    item.setdefault("seed", False)
    items.append(item)
    save_items(items)
    return item


def update_item(item_id: str, patch: dict) -> dict | None:
    items = list_items()
    for i, item in enumerate(items):
        if item.get("id") == item_id:
            updated = {**item, **patch, "id": item_id}
            items[i] = updated
            save_items(items)
            return updated
    return None


def delete_item(item_id: str) -> bool:
    items = [i for i in list_items() if i.get("id") != item_id]
    if len(items) == len(list_items()):
        return False
    save_items(items)
    return True


def list_searches(item_id: str | None = None) -> list[dict]:
    searches = _read("buyer_searches.json", [])
    if item_id is None:
        return searches
    return [s for s in searches if s.get("item_id") == item_id]


def add_search(item_id: str, sources: list[str]) -> dict:
    searches = _read("buyer_searches.json", [])
    rec = {
        "id": str(uuid.uuid4())[:8],
        "item_id": item_id,
        # V1 records the request only. Live buyer wiring is V2 — the
        # backend never fakes live buyer results and calls no live
        # marketplace API in V1.
        "sources": sources,
        "status": "recorded",
        "note": "Live buyer wiring is V2. This request is recorded; check the sources by hand for now.",
    }
    searches.append(rec)
    _write("buyer_searches.json", searches)
    return rec


def list_buyers(item_id: str) -> list[dict]:
    return [b for b in _read("buyers.json", []) if b.get("item_id") == item_id]


def add_buyer(item_id: str, data: dict) -> dict:
    buyers = _read("buyers.json", [])
    rec = {"id": str(uuid.uuid4())[:8], "item_id": item_id, **data}
    buyers.append(rec)
    _write("buyers.json", buyers)
    return rec


# --- Flip dashboard: properties + property buyers (2026-12-18 rework) ---
# Same JSON store pattern. Seed files are SAMPLE-labelled; real
# properties Deo enters replace them. Computed math is attached on
# read by backend.flip, never stored.

def list_properties() -> list[dict]:
    return _read("properties.json", [])


def save_properties(props: list[dict]) -> None:
    _write("properties.json", props)


def get_property(prop_id: str) -> dict | None:
    for prop in list_properties():
        if prop.get("id") == prop_id:
            return prop
    return None


def add_property(data: dict) -> dict:
    props = list_properties()
    prop = dict(data)
    prop["id"] = str(uuid.uuid4())[:8]
    prop.setdefault("seed", False)
    props.append(prop)
    save_properties(props)
    return prop


def update_property(prop_id: str, patch: dict) -> dict | None:
    props = list_properties()
    for i, prop in enumerate(props):
        if prop.get("id") == prop_id:
            updated = {**prop, **patch, "id": prop_id}
            props[i] = updated
            save_properties(props)
            return updated
    return None


def delete_property(prop_id: str) -> bool:
    props = list_properties()
    kept = [p for p in props if p.get("id") != prop_id]
    if len(kept) == len(props):
        return False
    save_properties(kept)
    return True


def list_property_buyers() -> list[dict]:
    return _read("property_buyers.json", [])


def add_property_buyer(data: dict) -> dict:
    buyers = list_property_buyers()
    rec = {"id": str(uuid.uuid4())[:8], **data}
    rec.setdefault("seed", False)
    buyers.append(rec)
    _write("property_buyers.json", buyers)
    return rec


def delete_property_buyer(buyer_id: str) -> bool:
    buyers = list_property_buyers()
    kept = [b for b in buyers if b.get("id") != buyer_id]
    if len(kept) == len(buyers):
        return False
    _write("property_buyers.json", kept)
    return True
