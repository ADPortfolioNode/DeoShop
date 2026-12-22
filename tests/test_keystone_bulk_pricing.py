"""Deo 2026-12-22: Printful vendor store buy-in; paid orders honored,
display already keystoned; profit uses item cost not retail; customer
sale price keystoned; wholesale = cost + $5 negotiation room
(correction 2026-12-22, supersedes half-margin); profit = retail - cost."""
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
    assert pricing.wholesale_unit_price(10) == 15  # cost + $5 room
    assert pricing.bulk_unit_price(30, 10) == 15  # retail not in formula
    assert pricing.bulk_unit_price(19.19, 13.50) == 18.50
    assert pricing.bulk_unit_price(30, None) is None  # unknown honest


def test_profile_wholesale_cost_plus_five_negotiation_room():
    p = wholesale.product_profile(TEE)
    assert p["customer_price"] == 19.19 and p["unit_cost"] == 13.50
    assert p["profit_margin"] == 5.69 and p["bulk_unit_price"] == 18.50
    assert p["wholesale_unit_price"] == 18.50 and p["negotiation_room"] == 5
    assert all(t["unit_price"] == 18.50 for t in p["tiers"])
    assert "paid orders honored" in p["vendor_fulfilment"]
    assert "wholesale = cost + $5 negotiation room" in p["pricing_rule"]
    assert p["cost_floor"] == 13.50 and "never break the cost floor" in p["negotiation"]
    out = wholesale.wholesale_workflow(TEE, [])
    assert "customer pays retail $19.19" in out["inference"]
    assert "wholesale $18.5/unit" in out["inference"]
    assert "Wholesale price $18.5/unit" in out["pitch_draft"]


def test_profit_unknown_until_cost_known_not_retail():
    unknown = {**TEE, "buy_in": 0, "meta": {"source_system": "stainlessdeoism"}}
    e = store.enrich(unknown, 0.10)
    assert e["profit"] is None and e["gate"] == "needs cost"
    assert "not profit" in e["profit_basis"]
    known = store.enrich(TEE, 0.10)
    # profit = retail - cost = 19.19 - 13.50 = 5.69
    assert known["profit"] == 5.69 and known["gate"] != "free"


def test_ui_and_concierge_bulk_profit():
    app = (REPO / "frontend/src/App.jsx").read_text()
    for needle in ("wholesale = cost + $5 negotiation room",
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
