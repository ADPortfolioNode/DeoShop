"""DeoShop backend — FastAPI, PocketPro style.

DeoShop is retail online products (Deo, 2026-12-18): ConciergeShopper
free-first resale. Scope: retail dashboard, config, items (JSON store),
Hustle Concierge ranking, possible sales from recorded comps, and
buyer-search recording. Live buyer wiring is V2: nothing here calls a
live marketplace API or invents buyers. Real estate is PocketProRE.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import hustle, scoring, store

APP_NAME = "DeoShop"
VERSION = "0.3.0"

app = FastAPI(title=APP_NAME)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Models ---


class Comp(BaseModel):
    source: str
    sold_price: float
    date: str = ""


class ItemIn(BaseModel):
    title: str
    photos: list[str] = []
    condition: str = ""
    category: str = ""
    location: str = ""
    source: str = ""
    buy_in: float = 0
    requested_price: float | None = None
    market_max: float | None = None
    comps: list[Comp] = []
    negotiated_price: float | None = None
    estimated_days_to_return: int | None = None
    notes: str = ""
    seed: bool = False


class ItemPatch(BaseModel):
    title: str | None = None
    photos: list[str] | None = None
    condition: str | None = None
    category: str | None = None
    location: str | None = None
    source: str | None = None
    buy_in: float | None = None
    requested_price: float | None = None
    market_max: float | None = None
    comps: list[Comp] | None = None
    negotiated_price: float | None = None
    estimated_days_to_return: int | None = None
    notes: str | None = None


class BuyerIn(BaseModel):
    name: str
    contact: str = ""
    source: str = ""
    social_links: list[str] = []
    notes: str = ""
    # Retail flip mechanism: the top price this buyer will pay, what
    # they want, and where they are — used to rank buyers by spread
    # and probability against the product's sales profile.
    max_price: float | None = None
    wants: list[str] = []
    location: str = ""
    status: str = "new"


class FindBuyersIn(BaseModel):
    sources: list[str] = []


# --- Health ---


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": VERSION}


def _scored(items: list[dict]) -> list[dict]:
    """Attach probability-of-sale scoring + sales-profile metadata."""
    fee_rate = store.get_config().get("fee_rate", 0.10)
    buyers = store.list_all_buyers()
    searches = store.list_searches()
    return [scoring.enrich_scored(i, items, buyers, searches, fee_rate) for i in items]


def _scored_one(item: dict) -> dict:
    fee_rate = store.get_config().get("fee_rate", 0.10)
    enriched = store.enrich(item, fee_rate)
    return scoring.enrich_scored(
        enriched, store.list_enriched(), store.list_all_buyers(),
        store.list_searches(), fee_rate,
    )


# --- Config ---


@app.get("/api/config")
def get_config():
    return store.get_config()


@app.post("/api/config")
def post_config(cfg: dict):
    # Merge over defaults so a partial post never drops a key.
    current = store.get_config()
    merged = {**current, **cfg}
    if "sources" in cfg:
        merged["sources"] = {**current["sources"], **cfg["sources"]}
    if "seller" in cfg:
        merged["seller"] = {**current["seller"], **cfg["seller"]}
    return store.save_config(merged)


# --- Items ---


@app.get("/api/items")
def list_items():
    return _scored(store.list_enriched())


@app.post("/api/items", status_code=201)
def create_item(item: ItemIn):
    return _scored_one(store.add_item(item.model_dump()))


@app.get("/api/items/{item_id}")
def get_one_item(item_id: str):
    item = store.get_item(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    return _scored_one(item)


@app.put("/api/items/{item_id}")
def update_one_item(item_id: str, patch: ItemPatch):
    updated = store.update_item(item_id, patch.model_dump(exclude_unset=True))
    if updated is None:
        raise HTTPException(404, "item not found")
    return _scored_one(updated)


@app.delete("/api/items/{item_id}")
def delete_one_item(item_id: str):
    if not store.delete_item(item_id):
        raise HTTPException(404, "item not found")
    return {"deleted": item_id}


# --- Hustle Concierge ---


@app.get("/api/hustle")
def hustle_ranking():
    ranked = hustle.rank_items(_scored(store.list_enriched()))
    return {
        "rule": "Free items first, then highest profit. A buy-in under $100 only surfaces as 'consider' when profit is over $1,000.",
        "items": ranked,
    }


# --- Possible sales ---


@app.get("/api/items/{item_id}/sales")
def possible_sales(item_id: str):
    item = store.get_item(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    return {
        "item_id": item_id,
        "sales": hustle.possible_sales(item),
        "summary": hustle.sales_summary(item),
        "note": "Computed only from this item's recorded sold-listing comps. No comps, no sales listed.",
    }


# --- Buyers (V1: recorded requests + user-recorded buyers only) ---


@app.post("/api/items/{item_id}/find-buyers", status_code=201)
def find_buyers(item_id: str, body: FindBuyersIn):
    item = store.get_item(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    cfg = store.get_config()
    sources = body.sources or [s for s, on in cfg["sources"].items() if on]
    rec = store.add_search(item_id, sources)
    scored = _scored_one(item)
    return {
        "request": rec,
        "break_even_buyer_price": scored["break_even_buyer_price"],
        "buyers": scoring.match_buyers(
            scored, store.list_buyers(item_id), scored["sales_profile"],
            store.get_config().get("fee_rate", 0.10),
        ),
        "note": "V1 records the buyer-search request. Live buyer wiring is V2 — no live marketplace API was called and no buyers were invented.",
    }


@app.get("/api/items/{item_id}/buyers")
def list_item_buyers(item_id: str):
    item = store.get_item(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    scored = _scored_one(item)
    return {
        "item_id": item_id,
        "purchase_price": scored["purchase_price"],
        "break_even_buyer_price": scored["break_even_buyer_price"],
        "sales_profile": scored["sales_profile"],
        "buyers": scoring.match_buyers(
            scored, store.list_buyers(item_id), scored["sales_profile"],
            store.get_config().get("fee_rate", 0.10),
        ),
        "note": "Buyers are people you recorded, ranked by spread over purchase price + fees. The app never invents a buyer.",
    }


@app.post("/api/items/{item_id}/buyers", status_code=201)
def add_item_buyer(item_id: str, buyer: BuyerIn):
    if store.get_item(item_id) is None:
        raise HTTPException(404, "item not found")
    return store.add_buyer(item_id, buyer.model_dump())


# --- Retail dashboard (home) ---


@app.get("/api/dashboard")
def retail_dashboard():
    """Home numbers for the retail loop, counted from the store itself.

    Counts are derived from the items/searches/buyers actually on file —
    never a hardcoded total. Profit totals only sum items that have a
    computed profit; unpriced items are counted, not guessed.
    """
    items = _scored(store.list_enriched())
    ranked = hustle.rank_items(items)
    priced = [i for i in items if i.get("profit") is not None]
    return {
        "rule": "Free products first, then highest profit. Little or no money out — free to sale is optimum.",
        "counts": {
            "items": len(items),
            "free_items": sum(1 for i in items if not (i.get("buy_in") or 0)),
            "demo_items": sum(1 for i in items if i.get("seed")),
            "buyer_searches": len(store.list_searches()),
            "buyers": len(store.list_all_buyers()),
        },
        "totals": {
            "profit_potential": round(sum(i["profit"] for i in priced), 2),
            "likely_profit": round(
                sum(i["likely_profit"] for i in items if i.get("likely_profit") is not None), 2
            ),
            "buy_in_total": round(sum(i.get("buy_in") or 0 for i in items), 2),
        },
        "best": ranked[0] if ranked else None,
        "items": ranked,
    }
