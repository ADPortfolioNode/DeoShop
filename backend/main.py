"""DeoShop backend — FastAPI, PocketPro style.

DeoShop is retail online products (Deo, 2026-12-18): ConciergeShopper
free-first resale. Scope: retail dashboard, config, items (JSON store),
Hustle Concierge ranking, possible sales from recorded comps, and
buyer-search recording. Live buyer wiring is V2: nothing here calls a
live marketplace API or invents buyers. Real estate is PocketProRE.
"""

from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import architecture, audit_ledger, buyermatch, checklist as checklist_gate, clones, focus, inference, containers, flip_resources, hub, itemsearch, printful, wholesale, deliverable, flipcart, govauctions, hustle, resale, retail_apis, salepoints, scoring, sources as source_adapters, store, trends, workflow
from .repository import BuyerRepository, ConfigRepository, ItemRepository, SearchRepository

items_repo = ItemRepository()
buyers_repo = BuyerRepository()
searches_repo = SearchRepository()
config_repo = ConfigRepository()
trend_service = trends.TrendService()
salepoint_service = salepoints.SalepointService()
govauction_service = govauctions.GovAuctionsService()

APP_NAME = "DeoShop"
VERSION = "0.5.0"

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
    # Noir catalog (Deo 2026-12-18): sort/filter/categorize fields.
    description: str = ""
    tags: list[str] = []
    meta: dict = {}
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
    description: str | None = None
    tags: list[str] | None = None
    meta: dict | None = None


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


class MoneyOutIn(BaseModel):
    amount: float
    reason: str
    item_id: str = ""


# --- Health ---


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": VERSION}


# --- Next-touch standards 1-11 (Deo 2026-12-30): brain, clones,
# inference, ADD-proof focus, checklist gate. Retail only; the one
# concierge identity answers, clones report to her. ---

@app.get("/api/concierge/architecture")
def concierge_architecture():
    return architecture.architecture()


@app.get("/api/concierge/next-touch")
def concierge_next_touch():
    return {
        "app": APP_NAME,
        "standards": checklist_gate.STANDARD_ACTIONS,
        "standard_count": len(checklist_gate.STANDARD_ACTIONS),
        "denise_verbose": checklist_gate.DENISE_VERBOSE_ACTIONS,
        "workflow": checklist_gate.workflow_checklist(),
        "architecture": architecture.architecture(),
    }


class InferIn(BaseModel):
    topic: str = ""
    evidence: list[str] = []
    resources: list[str] = []


@app.post("/api/concierge/infer")
def concierge_infer(body: InferIn):
    return inference.infer(body.topic, body.evidence, body.resources)


class CloneIn(BaseModel):
    task: str
    step: str = ""
    done: int = 0
    total: int = 0


@app.post("/api/concierge/clone")
def concierge_clone(body: CloneIn):
    clone = clones.make_clone(body.task, body.step)
    return {**clone,
            "report": clones.clone_report(clone, body.task,
                                          body.done, body.total)}


@app.get("/api/concierge/focus")
def concierge_focus(step: int = 1, selected: int = 0):
    return focus.focus_state(
        step=step, item_count=len(items_repo.list_enriched()),
        selected_count=selected)


def _scored(items: list[dict]) -> list[dict]:
    """Attach probability-of-sale scoring + sales-profile metadata.

    One indexed pass (scoring.score_many): profiles, buyers and
    searches are indexed once for the whole board, no N+1.
    """
    fee_rate = config_repo.get().get("fee_rate", 0.10)
    # Google Trends from cache only — scoring never hits the network.
    signals = {scoring.trend_keyword(i): trend_service.cached_signal(scoring.trend_keyword(i))
               for i in items if scoring.trend_keyword(i)}
    # Salepoint evidence from cache only — scoring never hits the network.
    sale_signals = {}
    for i in items:
        cached = salepoint_service.cached(salepoints.clean_query(i.get("title", "")))
        if cached:
            sale_signals[i.get("id")] = salepoints.evidence_signal(cached)
    return scoring.score_many(items, buyers_repo.list_all(),
                              searches_repo.list_all(), fee_rate,
                              trend_signals=signals,
                              salepoint_signals=sale_signals)


def _scored_one(item: dict) -> dict:
    fee_rate = config_repo.get().get("fee_rate", 0.10)
    enriched = store.enrich(item, fee_rate)
    keyword = scoring.trend_keyword(enriched)
    cached = salepoint_service.cached(salepoints.clean_query(item.get("title", "")))
    return scoring.enrich_scored(
        enriched, items_repo.list_enriched(), buyers_repo.list_all(),
        searches_repo.list_all(), fee_rate,
        trend_signal=trend_service.cached_signal(keyword) if keyword else None,
        salepoint_signal=salepoints.evidence_signal(cached) if cached else None,
    )


# --- Config ---


@app.get("/api/config")
def get_config():
    return config_repo.get()


@app.post("/api/config")
def post_config(cfg: dict):
    # Merge over defaults so a partial post never drops a key.
    current = config_repo.get()
    merged = {**current, **cfg}
    if "sources" in cfg:
        merged["sources"] = {**current["sources"], **cfg["sources"]}
    if "seller" in cfg:
        merged["seller"] = {**current["seller"], **cfg["seller"]}
    if "stainless" in cfg:
        merged["stainless"] = {**current.get("stainless", {}),
                               **cfg["stainless"]}
    saved = config_repo.save(merged)
    audit_ledger.record("security", "config_saved", "config", "config",
                        detail={"sources": saved.get("sources", {})})
    return saved


# --- Items ---


@app.get("/api/items")
def list_items():
    return _scored(items_repo.list_enriched())


@app.post("/api/items", status_code=201)
def create_item(item: ItemIn):
    created = items_repo.add(item.model_dump())
    audit_ledger.record("user", "item_created", "item", created["id"],
                        amount=-(created.get("buy_in") or 0) or None,
                        detail={"title": created.get("title", ""),
                                "purchase_price": created.get("buy_in") or 0})
    return _scored_one(created)


@app.get("/api/items/{item_id}")
def get_one_item(item_id: str):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    return _scored_one(item)


@app.put("/api/items/{item_id}")
def update_one_item(item_id: str, patch: ItemPatch):
    changes = patch.model_dump(exclude_unset=True)
    updated = items_repo.update(item_id, changes)
    if updated is None:
        raise HTTPException(404, "item not found")
    money = changes.get("negotiated_price")
    audit_ledger.record(
        "financial" if money is not None else "user",
        "item_negotiated" if money is not None else "item_updated",
        "item", item_id, amount=money,
        detail={"fields": sorted(changes.keys())},
    )
    return _scored_one(updated)


@app.delete("/api/items/{item_id}")
def delete_one_item(item_id: str):
    if not items_repo.delete(item_id):
        raise HTTPException(404, "item not found")
    audit_ledger.record("user", "item_deleted", "item", item_id)
    return {"deleted": item_id}


# --- Hustle Concierge ---


@app.get("/api/hustle")
def hustle_ranking():
    ranked = hustle.rank_items(_scored(items_repo.list_enriched()))
    return {
        "rule": "Free items first, then highest profit. A buy-in under $100 only surfaces as 'consider' when profit is over $1,000.",
        "items": ranked,
    }


# --- Possible sales ---


@app.get("/api/items/{item_id}/sales")
def possible_sales(item_id: str):
    item = items_repo.get(item_id)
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
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    cfg = config_repo.get()
    sources = body.sources or [s for s, on in cfg["sources"].items() if on]
    rec = searches_repo.add(item_id, sources)
    audit_ledger.record("user", "buyer_search_recorded", "item", item_id,
                        detail={"sources": sources})
    scored = _scored_one(item)
    return {
        "request": rec,
        "source_plans": source_adapters.plan_searches(item, sources),
        "break_even_buyer_price": scored["break_even_buyer_price"],
        "buyers": scoring.match_buyers(
            scored, buyers_repo.list_for_item(item_id), scored["sales_profile"],
            config_repo.get().get("fee_rate", 0.10),
        ),
        "note": "V1 records the buyer-search request. Live buyer wiring is V2 — no live marketplace API was called and no buyers were invented.",
    }


@app.get("/api/items/{item_id}/buyers")
def list_item_buyers(item_id: str):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    scored = _scored_one(item)
    return {
        "item_id": item_id,
        "purchase_price": scored["purchase_price"],
        "break_even_buyer_price": scored["break_even_buyer_price"],
        "sales_profile": scored["sales_profile"],
        "buyers": scoring.match_buyers(
            scored, buyers_repo.list_for_item(item_id), scored["sales_profile"],
            config_repo.get().get("fee_rate", 0.10),
        ),
        "note": "Buyers are people you recorded, ranked by spread over purchase price + fees. The app never invents a buyer.",
    }


@app.get("/api/item-search")
def item_search(q: str = ""):
    return itemsearch.item_search(items_repo.list_enriched(), q)


@app.get("/api/items/{item_id}/buyer-matches")
def item_buyer_matches(item_id: str):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    return buyermatch.buyer_matches(item, buyers_repo.list_all())


@app.get("/api/items/{item_id}/wholesale")
def item_wholesale(item_id: str):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    return wholesale.wholesale_workflow(item, buyers_repo.list_all())


@app.get("/api/items/{item_id}/franchise-custom-art")
def item_franchise_custom_art(item_id: str):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    return wholesale.franchise_custom_art(item, buyers_repo.list_all())


# --- Printful vendor costs: cost = Printful.com price; wholesale = cost + $5 negotiation room ---
@app.get("/api/printful/status")
def printful_status():
    return printful.status()


@app.post("/api/printful/sync-costs")
def printful_sync_costs():
    try:
        result = printful.sync_costs()
    except Exception as exc:  # honest status, catalog untouched
        raise HTTPException(502, f"Printful sync failed: {type(exc).__name__}: {exc}")
    if result.get("fetched"):
        audit_ledger.record("user", "printful_costs_synced", "printful",
                            "printful.com", detail={"matched": result["matched"]})
    return result


@app.get("/api/items/{item_id}/printful-cost")
def item_printful_cost(item_id: str):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    return {**printful.cost_breakdown(item), "status": printful.status()}


class PrintfulBaseCostIn(BaseModel):
    base_cost: float


@app.post("/api/items/{item_id}/printful-cost")
def record_printful_cost(item_id: str, body: PrintfulBaseCostIn):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    try:
        breakdown = printful.record_manual_base_cost(item, body.base_cost)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    items_repo.update(item_id, {"buy_in": item["buy_in"], "meta": item["meta"]})
    audit_ledger.record("user", "printful_cost_recorded", "item", item_id,
                        amount=item["buy_in"], detail={"base_cost": body.base_cost})
    return breakdown


@app.post("/api/items/{item_id}/buyers", status_code=201)
def add_item_buyer(item_id: str, buyer: BuyerIn):
    if items_repo.get(item_id) is None:
        raise HTTPException(404, "item not found")
    created = buyers_repo.add(item_id, buyer.model_dump())
    audit_ledger.record("user", "buyer_added", "item", item_id,
                        amount=created.get("max_price"),
                        detail={"buyer": created.get("name", "")})
    return created


# --- Retail dashboard (home) ---


@app.get("/api/dashboard")
def retail_dashboard():
    """Home numbers for the retail loop, counted from the store itself.

    Counts are derived from the items/searches/buyers actually on file —
    never a hardcoded total. Profit totals only sum items that have a
    computed profit; unpriced items are counted, not guessed.
    """
    items = _scored(items_repo.list_enriched())
    ranked = hustle.rank_items(items)
    priced = [i for i in items if i.get("profit") is not None]
    return {
        "rule": "Free products first, then highest profit. Little or no money out — free to sale is optimum.",
        "counts": {
            "items": len(items),
            "free_items": sum(1 for i in items if not (i.get("buy_in") or 0)),
            "demo_items": sum(1 for i in items if i.get("seed")),
            "buyer_searches": len(searches_repo.list_all()),
            "buyers": len(buyers_repo.list_all()),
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


# --- Three pillars: audit ledger + admin money-out ---
# Security / crisis / fault recreation + financial auditing, scaled
# from funkStudio. Admin actions need DEOSHOP_ADMIN_TOKEN in the local
# .env (header X-DeoShop-Admin); no token configured = honestly off.


def _require_admin(token: str | None) -> None:
    if not audit_ledger.admin_authorized(token):
        raise HTTPException(
            403,
            "Admin only. Set DEOSHOP_ADMIN_TOKEN in your local .env and send it as X-DeoShop-Admin.",
        )


@app.get("/api/admin/audit")
def admin_audit(x_deoshop_admin: str | None = Header(default=None)):
    _require_admin(x_deoshop_admin)
    return {"entries": audit_ledger.entries(), "verify": audit_ledger.verify_chain()}


@app.get("/api/admin/audit/verify")
def admin_audit_verify(x_deoshop_admin: str | None = Header(default=None)):
    _require_admin(x_deoshop_admin)
    return audit_ledger.verify_chain()


@app.get("/api/admin/audit/export")
def admin_audit_export(x_deoshop_admin: str | None = Header(default=None)):
    _require_admin(x_deoshop_admin)
    exported = audit_ledger.entries(limit=100000)
    audit_ledger.record("security", "audit_exported", "audit", "ledger",
                        actor="admin", detail={"entries": len(exported)})
    return {"entries": exported, "verify": audit_ledger.verify_chain(),
            "retention": audit_ledger.retention_status()}


@app.get("/api/admin/audit/retention")
def admin_audit_retention(x_deoshop_admin: str | None = Header(default=None)):
    _require_admin(x_deoshop_admin)
    return audit_ledger.retention_status()


@app.post("/api/admin/audit/archive")
def admin_audit_archive(x_deoshop_admin: str | None = Header(default=None)):
    _require_admin(x_deoshop_admin)
    result = audit_ledger.archive_old()
    audit_ledger.record("security", "audit_archived", "audit", "ledger",
                        actor="admin", detail={"archived": result["archived"]})
    return result


@app.post("/api/admin/money-out", status_code=201)
def admin_money_out(body: MoneyOutIn,
                    x_deoshop_admin: str | None = Header(default=None)):
    """Money leaving the shop (refund, payout, fee) — admin only, ledgered."""
    _require_admin(x_deoshop_admin)
    if body.amount <= 0:
        raise HTTPException(400, "amount must be more than zero")
    if not body.reason.strip():
        raise HTTPException(400, "say why the money is going out")
    entry = audit_ledger.record(
        "financial", "money_out", "item" if body.item_id else "shop",
        body.item_id or "shop", actor="admin", amount=-abs(body.amount),
        detail={"reason": body.reason.strip()},
    )
    return {"recorded": entry}


# --- Google Trends (free, honest, cached) ---


@app.get("/api/trends/status")
def trends_status():
    return trend_service.status()


@app.get("/api/items/{item_id}/trend")
def item_trend(item_id: str):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    keyword = scoring.trend_keyword(item)
    return {"keyword": keyword, "signal": trend_service.cached_signal(keyword)}


@app.post("/api/items/{item_id}/trend/refresh")
def item_trend_refresh(item_id: str):
    """Explicit live fetch, one attempt. A 429 records honest status."""
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    keyword = scoring.trend_keyword(item)
    signal = trend_service.refresh(keyword)
    audit_ledger.record("user", "trend_refreshed", "item", item_id,
                        detail={"keyword": keyword, "status": signal["status"],
                                "direction": signal["direction"]})
    return {"keyword": keyword, "signal": signal}


# --- Real-world salepoints (Deo 2026-12-18) ---
# Where a product actually sells: live asking-price evidence from
# OfferUp + Poshmark public search; eBay sold prices need an API key;
# other channels block automated reads / are login-walled and show
# hand-open links with honest status. Never faked prices.


class SalepointSearchIn(BaseModel):
    query: str
    buy_in: float = 0


@app.get("/api/salepoints/status")
def salepoints_status():
    return salepoint_service.status()


@app.post("/api/salepoints/search")
def salepoints_search(body: SalepointSearchIn):
    query = body.query.strip()
    if not query:
        raise HTTPException(400, "type what the product is first")
    result = salepoint_service.search(query, body.buy_in)
    audit_ledger.record("user", "salepoints_searched", "salepoints", query,
                        detail={"listings_found": result["evidence"]["listings_found"],
                                "live_channels": result["evidence"]["live_channels"]})
    return result


@app.get("/api/items/{item_id}/salepoints")
def item_salepoints(item_id: str):
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    query = salepoints.clean_query(item.get("title", ""))
    cached = salepoint_service.cached(query)
    if cached:
        return {**cached, "item_id": item_id, "from_cache": True}
    return {**salepoints.directory(query, item.get("buy_in") or 0),
            "item_id": item_id, "from_cache": False}


@app.post("/api/items/{item_id}/salepoints/search")
def item_salepoints_search(item_id: str):
    """Explicit live search, one attempt per live channel."""
    item = items_repo.get(item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    query = salepoints.clean_query(item.get("title", ""))
    result = salepoint_service.search(query, item.get("buy_in") or 0)
    audit_ledger.record("user", "salepoints_searched", "item", item_id,
                        detail={"query": query,
                                "listings_found": result["evidence"]["listings_found"],
                                "live_channels": result["evidence"]["live_channels"]})
    return {**result, "item_id": item_id, "from_cache": False}


# --- Workflow search (Deo 2026-12-18) ---
# One prominent search runs the whole workflow: your catalog +
# real-world salepoints + scoring, ranked by what you keep.


class WorkflowSearchIn(BaseModel):
    query: str
    buy_in: float = 0


@app.post("/api/workflow/search")
def workflow_search(body: WorkflowSearchIn):
    query = body.query.strip()
    if not query:
        raise HTTPException(400, "type what the product is first")
    # Step 1: your catalog. Step 2: live salepoints (one attempt per
    # live channel, honest badges for the rest). Step 3: re-score so
    # the chance it sells uses the fresh evidence from cache.
    salepoint_result = salepoint_service.search(query, body.buy_in)
    matches = workflow.match_catalog(_scored(items_repo.list_enriched()), query)
    ranked = workflow.rank_by_keep(matches, salepoint_result)
    audit_ledger.record("user", "workflow_searched", "workflow", query,
                        detail={"catalog_matches": len(matches),
                                "listings_found": salepoint_result["evidence"]["listings_found"],
                                "live_channels": salepoint_result["evidence"]["live_channels"]})
    return {
        "query": query, "buy_in": body.buy_in,
        "steps": workflow.steps(query, matches, salepoint_result, ranked),
        "verdict": workflow.verdict(query, matches, salepoint_result, ranked),
        "catalog_matches": matches,
        "ranked_by_keep": ranked,
        "salepoints": salepoint_result,
        "note": "Asking prices are not sold prices. Net keep is after typical fees and your buy-in, before shipping. Blocked channels open by hand — no price is guessed.",
    }


# --- Highest-resale start board (Deo 2026-12-18) ---
# DeoShop starts with the hunt: Craigslist + Facebook Marketplace
# named first (hand-open links + paste-a-listing scoring; both block
# automated reads / are login-walled, verified 2026-12-18), ranked
# board from live OfferUp/Poshmark categories, highest keep first.


@app.get("/api/resale/board")
def resale_board():
    """Cached board only — no network until Search live is tapped."""
    return {**resale.board(salepoint_service, refresh=False),
            "ranked_pastes": resale.list_pastes()}


@app.post("/api/resale/board/refresh")
def resale_board_refresh():
    """One live attempt per board category; honest status kept."""
    result = resale.board(salepoint_service, refresh=True)
    audit_ledger.record("user", "resale_board_searched", "resale", "board",
                        detail={"opportunities": len(result["opportunities"]),
                                "categories": len(result["categories"])})
    return {**result, "ranked_pastes": resale.list_pastes()}


class PasteListingIn(BaseModel):
    source: str = "craigslist"
    title: str
    price: float = 0
    url: str = ""


@app.post("/api/resale/paste", status_code=201)
def resale_paste(body: PasteListingIn):
    title = body.title.strip()
    if not title:
        raise HTTPException(400, "paste the listing title first")
    if body.price < 0:
        raise HTTPException(400, "price cannot be below free")
    result = resale.score_paste(salepoint_service, body.source, title,
                                body.price, body.url)
    audit_ledger.record("user", "resale_listing_pasted", "resale",
                        result["paste"]["id"],
                        detail={"source": body.source, "title": title,
                                "price": body.price,
                                "keep_estimate": result["paste"]["keep_estimate"]})
    return result


@app.delete("/api/resale/paste/{paste_id}")
def resale_paste_delete(paste_id: str):
    if not resale.delete_paste(paste_id):
        raise HTTPException(404, "pasted listing not found")
    return {"deleted": paste_id, "ranked_pastes": resale.list_pastes()}


# --- Free retail APIs + StainlessDeoism autoload (Deo 2026-12-18) ---
# WooCommerce Store API is free/keyless/public: stainlessdeoism.biz
# products autoload into the catalog (photos/prices, upsert, never
# duplicates). Sample-only and needs-key APIs are labelled honestly.


@app.get("/api/retail-apis")
def retail_apis_status():
    return {"free_apis": retail_apis.free_apis(),
            "stainless": retail_apis.status()}


@app.get("/api/stainless/status")
def stainless_status():
    return retail_apis.status()


class StainlessAutoloadIn(BaseModel):
    force: bool = False


@app.post("/api/stainless/autoload")
def stainless_autoload(body: StainlessAutoloadIn):
    result = retail_apis.autoload(force=body.force)
    if result.get("fetched"):
        audit_ledger.record(
            "user", "stainless_autoloaded", "stainless", "stainlessdeoism.biz",
            detail={"status": result.get("last_status"),
                    "counts": result.get("counts")})
    return result


# --- Online deliverable flip goods (Deo 2026-12-19) ---
# Hit Find: live online listings searched, flippable ones auto-add
# to the catalog (upsert, never duplicates), realtime event stream
# drives the animated radar of places + items. Click item = detail.


class DeliverableFindIn(BaseModel):
    query: str
    max_price: float | None = None


@app.post("/api/deliverable/find")
def deliverable_find(body: DeliverableFindIn):
    query = body.query.strip()
    if not query:
        raise HTTPException(400, "type what to find first")
    if body.max_price is not None and body.max_price < 0:
        raise HTTPException(400, "max price cannot be below free")
    result = deliverable.find(salepoint_service, query, body.max_price)
    # Score the auto-added items so click-through detail shows
    # keep/chance like every other product.
    scored = {i["id"]: i for i in _scored(items_repo.list_enriched())}
    result["items"] = [scored.get(i["id"], i) for i in result["items"]]
    audit_ledger.record("user", "deliverable_found", "deliverable", query,
                        detail={"listings_found": result["listings_found"],
                                "flippable": len(result["flippable"]),
                                "counts": result["counts"]})
    return result


# --- Government auctions purchase side (Deo 2026-12-20) ---
# GovAuctions/GSA surplus in Find items: live lots, sold comps,
# flip scoring likely keep, plain bid ceiling, Trends cardinal.
# No bidding automation — bid by hand at the source link.


class GovAuctionSearchIn(BaseModel):
    query: str
    state: str = ""
    zip_code: str = ""
    radius_miles: int | None = None
    max_bid: float | None = None


@app.get("/api/flip-resources")
def flip_resources_list():
    """Flip-buying resources Deo sent in — open by hand, honest."""
    return flip_resources.flip_resources()


# --- Shipping containers (Deo 2026-12-28) ---
# Free MCP APIs (Western Container Sales + Container Corridor),
# spidered parent-child: parents are the APIs, children their tools.
# No key, no account. Delivered vs depot prices never conflated.


@app.get("/api/containers/spider")
def containers_spider():
    """Parent-child spider: each free API and its child tools."""
    return containers.spider()


class ContainerSearchIn(BaseModel):
    zip_code: str
    size: str = ""
    condition: str = "any"
    max_price: float | None = None


@app.post("/api/containers/search")
def containers_search(body: ContainerSearchIn):
    try:
        result = containers.search_containers(
            body.zip_code, size=body.size.strip(),
            condition=body.condition.strip() or "any",
            max_price=body.max_price)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    audit_ledger.record("user", "containers_searched", "containers",
                        result["zip_code"],
                        detail={"offers": result["count"],
                                "counts": result["counts_by_source"],
                                "status": result["status"]})
    return result


class ContainerDeliveryIn(BaseModel):
    zip_code: str
    sku: str


@app.post("/api/containers/delivery")
def containers_delivery(body: ContainerDeliveryIn):
    try:
        return containers.check_delivery(body.zip_code, body.sku)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


# --- Hub: one buy/sell spine + PayPal payment (Deo 2026-12-28) ---
# Find -> Rate -> Select -> Buyers -> Pay (PayPal.Me) -> Ledger.
# Parent-child API registry; payment link built, never sent/paid here.


@app.get("/api/hub")
def hub_view():
    return hub.hub(config_repo.get())


class PaymentLinkIn(BaseModel):
    amount: float | None = None
    label: str = ""


@app.post("/api/hub/payment-link")
def hub_payment_link(body: PaymentLinkIn):
    seller = config_repo.get().get("seller") or {}
    try:
        result = hub.payment_link(seller.get("paypal_me", ""),
                                  amount=body.amount,
                                  label=body.label.strip())
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    audit_ledger.record("user", "payment_link_built", "hub",
                        body.label.strip() or "payment",
                        detail={"ready": result["ready"],
                                "amount": body.amount,
                                "sent": False, "paid": False})
    return result


@app.get("/api/govauctions/status")
def govauctions_status():
    return govauction_service.status()


@app.post("/api/govauctions/search")
def govauctions_search(body: GovAuctionSearchIn):
    query = body.query.strip()
    if not query:
        raise HTTPException(400, "type what to look for at government auctions first")
    if body.max_bid is not None and body.max_bid < 0:
        raise HTTPException(400, "max bid cannot be below free")
    fee_rate = config_repo.get().get("fee_rate", 0.10)
    # Trends cardinal from cache only — search never hammers Google.
    trend_signal = trend_service.cached_signal(query.lower())
    result = govauction_service.search(
        query, state=body.state.strip().upper(), zip_code=body.zip_code.strip(),
        radius_miles=body.radius_miles, max_bid=body.max_bid,
        fee_rate=fee_rate, trend_signal=trend_signal)
    audit_ledger.record("user", "govauctions_searched", "govauctions", query,
                        detail={"lots": result["count"],
                                "listings_status": result["listings_status"],
                                "comps_status": result["comps_status"]})
    return result


# --- Flip cart + full flip workflow (Deo 2026-12-19) ---
# Rate displayed per item + cart total; find buyers (bulk purchasers,
# merchants, marketplace/wanted channels, buyers on file); automated
# or confirm mode; drafts prepared, nothing sent without approval.


def _cart_view():
    scored = _scored(items_repo.list_enriched())
    demand = None
    if scored:
        cached = salepoint_service.cached(
            salepoints.clean_query(scored[0].get("title", "")))
        demand = salepoints.evidence_signal(cached) if cached else None
    return flipcart.cart_view(scored, buyers_repo.list_all(), demand)


@app.get("/api/flip-cart")
def flip_cart_get():
    return _cart_view()


class FlipCartIn(BaseModel):
    item_id: str


@app.post("/api/flip-cart/add")
def flip_cart_add(body: FlipCartIn):
    if items_repo.get(body.item_id) is None:
        raise HTTPException(404, "item not found")
    flipcart.add_to_cart(body.item_id)
    audit_ledger.record("user", "flip_cart_added", "item", body.item_id,
                        detail={})
    return _cart_view()


@app.delete("/api/flip-cart/{item_id}")
def flip_cart_remove(item_id: str):
    flipcart.remove_from_cart(item_id)
    return _cart_view()


class FlipModeIn(BaseModel):
    mode: str


@app.post("/api/flip-cart/mode")
def flip_cart_mode(body: FlipModeIn):
    try:
        flipcart.set_mode(body.mode)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    audit_ledger.record("user", "flip_mode_set", "flip_cart", body.mode,
                        detail={})
    return _cart_view()


@app.post("/api/flip-cart/prepare")
def flip_cart_prepare():
    scored = _scored(items_repo.list_enriched())
    seller = config_repo.get().get("seller") or {}
    state = flipcart.prepare(scored, seller)
    audit_ledger.record("user", "flip_prepared", "flip_cart", state["mode"],
                        detail={"items": len(state["prepared"]),
                                "sent": False})
    return _cart_view()


class FlipConfirmIn(BaseModel):
    step: str = "confirm"


@app.post("/api/flip-cart/confirm")
def flip_cart_confirm(body: FlipConfirmIn):
    flipcart.confirm_step(body.step)
    audit_ledger.record("user", "flip_step_confirmed", "flip_cart",
                        body.step, detail={})
    return _cart_view()
