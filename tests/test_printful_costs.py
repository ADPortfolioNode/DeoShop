"""Deo 2026-12-21: Printful is vendor; buy-in = base cost + $5
customization. Exact variant mapping needs his token — no guessed
costs from titles, margin recalculates only from recorded cost."""
import copy
import subprocess
from pathlib import Path

from backend import printful, wholesale

REPO = Path(__file__).resolve().parent.parent
TEE = {"id": "sd-1571", "title": "Radiate don't reflect Short-Sleeve Unisex d-Shirt",
       "category": "AI & Productivity Tools", "tags": ["stainlessdeoism"],
       "source": "StainlessDeoism.biz", "location": "StainlessDeoism.biz (online)",
       "requested_price": 19.19, "buy_in": 0, "photos": ["a.jpg"],
       "description": "tee", "meta": {"source_system": "stainlessdeoism",
                                      "store_product_id": 1571}}


def test_no_token_honest_unknown_nothing_fetched():
    items = [copy.deepcopy(TEE)]
    out = printful.sync_costs(items=items, env={}, save=False)
    assert out["badge"] == "NEEDS TOKEN" and out["fetched"] is False
    assert out["counts"] == {"deo_products": 1, "cost_known": 0, "cost_unknown": 1}
    assert items[0]["buy_in"] == 0  # never guessed
    assert "never guessed" in out["plain"]


def test_manual_base_plus_five_recalcs_margin():
    item = copy.deepcopy(TEE)
    b = printful.record_manual_base_cost(item, 8.50)
    assert b["buy_in"] == 13.50 and b["customization_fee"] == 5
    assert item["buy_in"] == 13.50 and item["meta"]["cost_known"] is True
    p = wholesale.product_profile(item)
    assert p["cost_known"] and p["retail_margin"] == 5.69
    assert p["printful_cost"]["badge"] == "PRINTFUL COST RECORDED BY HAND"
    # Deo 2026-12-22: bulk = cost 13.50 + half margin 5.69/2 = 16.35
    assert p["bulk_unit_price"] == 16.35 and p["bulk_profit"] == 2.85
    assert p["tiers"][0]["deo_margin"] == 2.85 and p["tiers"][0]["viable"] is True


def test_api_sync_exact_match_highest_variant_plus_five():
    items = [copy.deepcopy(TEE),
             {**copy.deepcopy(TEE), "id": "sd-2", "title": "Other Hoodie",
              "meta": {"source_system": "stainlessdeoism", "store_product_id": 2}}]

    def fetcher(url, token):
        assert token in ("test-token", "")  # catalog is public
        if url.endswith("/store/products?limit=100"):
            return {"result": [{"id": 900, "name": TEE["title"]},
                               {"id": 901, "name": "Not Deo Product"}]}
        if url.endswith("/store/products/900"):
            return {"result": {"sync_product": {"id": 900, "name": TEE["title"]},
                               "sync_variants": [{"variant_id": 11, "retail_price": "19.19"},
                                                 {"variant_id": 12, "retail_price": "23.19"}]}}
        if url.endswith("/store/products/901"):
            return {"result": {"sync_product": {"id": 901, "name": "Not Deo Product"},
                               "sync_variants": [{"variant_id": 11}]}}
        if url.endswith("/products/variant/11"):
            return {"result": {"variant": {"id": 11, "price": "8.50"}}}
        if url.endswith("/products/variant/12"):
            return {"result": {"variant": {"id": 12, "price": "10.00"}}}
        raise AssertionError(url)

    out = printful.sync_costs(items=items, env={"PRINTFUL_API_TOKEN": "test-token"},
                              fetcher=fetcher, save=False)
    assert out["matched"] == 1 and out["unmatched_items"] == 1
    assert out["unmatched_printful"][0]["name"] == "Not Deo Product"
    assert items[0]["buy_in"] == 15.00  # highest variant 10 + $5
    b = printful.cost_breakdown(items[0])
    assert (b["base_cost_low"], b["base_cost_high"], b["buy_in_low"]) == (8.5, 10.0, 13.5)
    assert b["badge"] == "PRINTFUL COST SYNCED"
    assert items[1]["buy_in"] == 0  # unmatched stays unknown


def test_concierge_and_ui_wiring():
    app = (REPO / "frontend/src/App.jsx").read_text()
    for needle in ("Sync Printful costs", "Record base + $5",
                   "Printful vendor cost", "sync-printful", "printful-cost"):
        assert needle in app
    js = ("import {parseCommand} from './frontend/src/concierge.js';"
          "const items=[{id:'sd-1',title:'Radiate t-shirt',category:'tshirts',tags:[]}];"
          "console.log(JSON.stringify([parseCommand('sync printful costs',items,[]),"
          "parseCommand('printful cost for radiate',items,[])]))")
    out = subprocess.run(["node", "--input-type=module", "-e", js],
                         cwd=REPO, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert '"sync-printful"' in out.stdout and '"printful-cost"' in out.stdout


def test_env_example_names_token_no_value():
    env = (REPO / ".env.example").read_text()
    assert "PRINTFUL_API_TOKEN=\n" in env and "PRINTFUL_STORE_ID=\n" in env


def test_wholesale_outlets_preferred_ranked_draft_only():
    out = wholesale.wholesale_workflow(TEE, [])
    assert out["channels"][0]["key"] == "wholesale_outlets"
    assert out["channels"][0]["badge"] == "OPEN BY HAND"
    assert any(q["kind"] == "wholesale_outlet" for q in out["queries"])
    assert "Wholesale outlets preferred" in out["inference"]
    assert "DRAFT ONLY" in out["pitch_draft"]
    assert out["buyers_on_file"] == []  # no invented contacts


def test_google_dial_in_quantified_relevance_open_by_hand():
    out = wholesale.wholesale_workflow(TEE, [])
    d = out["google_dial_in"]
    assert d == sorted(d, key=lambda x: -x["relevance_pct"])
    assert d[0]["lane"] == "wholesale outlets" and d[0]["relevance_pct"] >= 60
    assert all(x["badge"].startswith("OPEN BY HAND") for x in d)
    assert all(x["result_count"] is None and x["factors"] for x in d)
    assert all(x["url"].startswith("https://www.google.com/search?q=") for x in d)
    assert out["counts"]["google_dial_in"] == len(d)
