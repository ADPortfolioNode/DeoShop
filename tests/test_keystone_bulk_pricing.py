"""Deo 2026-12-22: Printful vendor store buy-in; paid orders honored,
display already keystoned; profit uses item cost not retail; customer
pays retail unless bulk, then bulk = Printful cost + half margin."""
import subprocess
from pathlib import Path
from backend import pricing, store, wholesale

REPO = Path(__file__).resolve().parent.parent
TEE = {"id": "sd-1", "title": "Radiate t-shirt", "category": "tshirts",
       "tags": ["tee"], "source": "StainlessDeoism.biz",
       "requested_price": 19.19, "buy_in": 13.50,
       "meta": {"source_system": "stainlessdeoism", "cost_known": True}}


def test_keystone_and_bulk_formula():
    assert pricing.keystone_display_price(10) == 20
    assert pricing.profit_margin(30, 10) == 20
    assert pricing.bulk_unit_price(30, 10) == 20  # 10 + half of 20
    assert pricing.bulk_unit_price(19.19, 13.50) == 16.35
    assert pricing.bulk_unit_price(30, None) is None
    assert pricing.bulk_unit_price(10, 10) is None  # no margin, no bulk


def test_profile_customer_retail_bulk_half_margin():
    p = wholesale.product_profile(TEE)
    assert p["customer_price"] == 19.19 and p["unit_cost"] == 13.50
    assert p["profit_margin"] == 5.69 and p["bulk_unit_price"] == 16.35
    assert all(t["unit_price"] == 16.35 for t in p["tiers"])
    assert "paid orders honored" in p["vendor_fulfilment"]
    assert "cost + half profit margin" in p["pricing_rule"]
    out = wholesale.wholesale_workflow(TEE, [])
    assert "customer pays retail $19.19" in out["inference"]
    assert "bulk $16.35/unit" in out["inference"]
    assert "Bulk price $16.35/unit" in out["pitch_draft"]


def test_profit_unknown_until_cost_known_not_retail():
    unknown = {**TEE, "buy_in": 0, "meta": {"source_system": "stainlessdeoism"}}
    e = store.enrich(unknown, 0.10)
    assert e["profit"] is None and e["gate"] == "needs cost"
    assert "not profit" in e["profit_basis"]
    known = store.enrich(TEE, 0.10)
    # 19.19 - 13.50 cost - 1.92 fees = 3.77 (cost-based, not retail)
    assert known["profit"] == 3.77 and known["gate"] != "free"


def test_ui_and_concierge_bulk_profit():
    app = (REPO / "frontend/src/App.jsx").read_text()
    for needle in ("bulk = Printful cost + half profit margin",
                   "Customer pays retail", "Paid orders are honored",
                   "needs cost"):
        assert needle in app
    js = ("import {parseCommand} from './frontend/src/concierge.js';"
          "const items=[{id:'sd-1',title:'Radiate t-shirt',category:'tshirts',tags:['tee']}];"
          "console.log(JSON.stringify([parseCommand('bulk price for radiate',items,[]),"
          "parseCommand('profit for radiate',items,[])]))")
    out = subprocess.run(["node", "--input-type=module", "-e", js],
                         cwd=REPO, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert out.stdout.count('"printful-cost"') == 2
