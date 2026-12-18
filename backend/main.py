"""DeoShop backend — FastAPI, PocketPro style.

V1 scope: config, items (JSON store), Hustle Concierge ranking, possible
sales from recorded comps, and buyer-search recording. Live buyer wiring
is V2: nothing here calls a live marketplace API or invents buyers.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import flip, hustle, property_apis, store

APP_NAME = "DeoShop"
VERSION = "0.2.0"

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


class FindBuyersIn(BaseModel):
    sources: list[str] = []


# --- Health ---


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": VERSION}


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
    return store.list_enriched()


@app.post("/api/items", status_code=201)
def create_item(item: ItemIn):
    return store.enrich(store.add_item(item.model_dump()), store.get_config().get("fee_rate", 0.10))


@app.get("/api/items/{item_id}")
def get_one_item(item_id: str):
    item = store.get_item(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    return store.enrich(item, store.get_config().get("fee_rate", 0.10))


@app.put("/api/items/{item_id}")
def update_one_item(item_id: str, patch: ItemPatch):
    updated = store.update_item(item_id, patch.model_dump(exclude_unset=True))
    if updated is None:
        raise HTTPException(404, "item not found")
    return store.enrich(updated, store.get_config().get("fee_rate", 0.10))


@app.delete("/api/items/{item_id}")
def delete_one_item(item_id: str):
    if not store.delete_item(item_id):
        raise HTTPException(404, "item not found")
    return {"deleted": item_id}


# --- Hustle Concierge ---


@app.get("/api/hustle")
def hustle_ranking():
    ranked = hustle.rank_items(store.list_enriched())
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
    return {
        "request": rec,
        "buyers": store.list_buyers(item_id),
        "note": "V1 records the buyer-search request. Live buyer wiring is V2 — no live marketplace API was called and no buyers were invented.",
    }


@app.get("/api/items/{item_id}/buyers")
def list_item_buyers(item_id: str):
    if store.get_item(item_id) is None:
        raise HTTPException(404, "item not found")
    return store.list_buyers(item_id)


@app.post("/api/items/{item_id}/buyers", status_code=201)
def add_item_buyer(item_id: str, buyer: BuyerIn):
    if store.get_item(item_id) is None:
        raise HTTPException(404, "item not found")
    return store.add_buyer(item_id, buyer.model_dump())


# --- Flip property dashboard (2026-12-18 rework) ---
# Start with the purchase price, find buyers who pay more than all-in
# cost, keep the difference. Rentals priced the same way. Free APIs
# only; key-needed sources report honest status, keys live in .env.


class PropertyIn(BaseModel):
    address: str
    area: str = ""
    kind: str = "flip"  # flip | rental | both
    purchase_price: float = Field(ge=0)
    closing_costs_buy: float = 0
    repairs: float = 0
    carrying_monthly: float = 0
    hold_months: float = 6
    target_buyer_price: float | None = None
    sell_fee_rate: float = 0.06
    target_profit: float = 25000
    monthly_rent: float | None = None
    monthly_expenses: float = 0
    vacancy_rate: float = 0.05
    notes: str = ""
    seed: bool = False


class PropertyPatch(BaseModel):
    address: str | None = None
    area: str | None = None
    kind: str | None = None
    purchase_price: float | None = None
    closing_costs_buy: float | None = None
    repairs: float | None = None
    carrying_monthly: float | None = None
    hold_months: float | None = None
    target_buyer_price: float | None = None
    sell_fee_rate: float | None = None
    target_profit: float | None = None
    monthly_rent: float | None = None
    monthly_expenses: float | None = None
    vacancy_rate: float | None = None
    notes: str | None = None


class PropertyBuyerIn(BaseModel):
    name: str
    contact: str = ""
    max_price: float | None = None
    areas: list[str] = []
    kind: str = ""
    proof: str = ""
    status: str = "new"
    seed: bool = False


class LookupIn(BaseModel):
    address: str


@app.get("/api/flip/dashboard")
def flip_dashboard():
    return flip.dashboard(store.list_properties(), store.list_property_buyers())


@app.get("/api/flip/apis")
def flip_apis():
    return {
        "apis": property_apis.api_status(),
        "note": "Free APIs only. Key-needed sources stay honest until a free key is in your local .env — keys never go in the repo.",
    }


@app.post("/api/flip/lookup")
def flip_lookup(body: LookupIn):
    if not body.address.strip():
        raise HTTPException(400, "type an address first")
    return property_apis.lookup_address(body.address.strip())


@app.post("/api/flip/calc")
def flip_calc(prop: PropertyIn):
    """Live preview math before saving — purchase price first."""
    return flip.enrich_property(prop.model_dump())


@app.get("/api/properties")
def list_properties():
    return [flip.enrich_property(p) for p in store.list_properties()]


@app.post("/api/properties", status_code=201)
def create_property(prop: PropertyIn):
    return flip.enrich_property(store.add_property(prop.model_dump()))


@app.get("/api/properties/{prop_id}")
def get_one_property(prop_id: str):
    prop = store.get_property(prop_id)
    if prop is None:
        raise HTTPException(404, "property not found")
    return flip.enrich_property(prop)


@app.put("/api/properties/{prop_id}")
def update_one_property(prop_id: str, patch: PropertyPatch):
    updated = store.update_property(prop_id, patch.model_dump(exclude_unset=True))
    if updated is None:
        raise HTTPException(404, "property not found")
    return flip.enrich_property(updated)


@app.delete("/api/properties/{prop_id}")
def delete_one_property(prop_id: str):
    if not store.delete_property(prop_id):
        raise HTTPException(404, "property not found")
    return {"deleted": prop_id}


@app.get("/api/properties/{prop_id}/buyers")
def property_buyers(prop_id: str):
    prop = store.get_property(prop_id)
    if prop is None:
        raise HTTPException(404, "property not found")
    matched = flip.match_buyers(prop, store.list_property_buyers())
    return {
        "property_id": prop_id,
        "break_even_buyer_price": flip.flip_math(prop)["break_even_buyer_price"],
        "buyers": matched,
        "note": "Buyers are people you recorded. The app never invents a buyer — add real buyers with their top price.",
    }


@app.get("/api/property-buyers")
def list_property_buyers():
    return store.list_property_buyers()


@app.post("/api/property-buyers", status_code=201)
def create_property_buyer(buyer: PropertyBuyerIn):
    return store.add_property_buyer(buyer.model_dump())


@app.delete("/api/property-buyers/{buyer_id}")
def delete_property_buyer(buyer_id: str):
    if not store.delete_property_buyer(buyer_id):
        raise HTTPException(404, "buyer not found")
    return {"deleted": buyer_id}
