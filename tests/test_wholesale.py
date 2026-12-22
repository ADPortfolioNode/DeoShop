"""Deo 2026-12-21: his items to wholesale sellers — products to
wholesalers/franchise buyers, high probability, legal, draft-only."""
import subprocess
from pathlib import Path
from backend import wholesale

REPO = Path(__file__).resolve().parent.parent
APP = (REPO / "frontend/src/App.jsx").read_text()
TEE = {"id": "sd-1", "title": "Radiate don't reflect t-shirt",
       "category": "tshirts", "tags": ["tee", "shirt"],
       "source": "StainlessDeoism.biz", "location": "StainlessDeoism.biz (online)",
       "requested_price": 20, "buy_in": 0, "photos": ["a.jpg", "b.jpg"],
       "description": "ring-spun cotton tee", "meta": {"source_system": "stainlessdeoism"}}
BUYERS = [
    {"id": "w1", "name": "Queens Boutique", "wants": ["wholesale tshirts"],
     "max_price": 12, "contact": "shop@example.com", "location": "Queens, NY",
     "notes": "franchise retailer", "status": "warm"},
    {"id": "r1", "name": "Retail Person", "wants": ["tshirts"], "max_price": 30},
]


def test_profile_tiers_cost_unknown_not_guessed():
    p = wholesale.product_profile(TEE)
    assert p["is_deo_product"] and p["apparel"]
    # Deo 2026-12-22: bulk from cost, never % of retail -> unknown
    assert p["bulk_unit_price"] is None and p["test_wholesale_price"] is None
    assert p["customer_price"] == 20 and p["profit_margin"] is None
    assert [t["moq"] for t in p["tiers"]] == [12, 24, 50, 100]
    assert all(t["unit_price"] is None and t["deo_margin"] is None
               for t in p["tiers"])  # cost unknown
    assert p["cost_known"] is False
    ready = {r["key"]: r["ok"] for r in p["readiness"]}
    assert ready["photos"] and not ready["real_cost"] and not ready["upc_gtin"]


def test_margin_only_with_real_cost():
    # retail 20, cost 6 -> margin 14, bulk 6+7=13, bulk profit 7
    p = wholesale.product_profile({**TEE, "buy_in": 6})
    assert p["cost_known"] and p["profit_margin"] == 14
    assert p["bulk_unit_price"] == 13 and p["bulk_profit"] == 7
    assert p["tiers"][0]["deo_margin"] == 7
    assert p["keystone_display_price"] == 12 and p["display_keystoned"]


def test_queries_metadata_wholesale_franchise():
    qs = [q["query"] for q in wholesale.wholesale_queries(TEE)]
    assert any("wholesale t-shirts" in q for q in qs)
    assert any("franchise" in q for q in qs)
    assert any("distributor" in q for q in qs)


def test_channels_ranked_high_probability_honest_badges():
    out = wholesale.wholesale_workflow(TEE, BUYERS)
    ch = out["channels"]
    assert ch == sorted(ch, key=lambda c: -c["probability_pct"])
    assert all(c["badge"] in {"OPEN BY HAND", "NEEDS ACCOUNT", "NEEDS KEY"} for c in ch)
    assert all(c["factors"] for c in ch)
    assert out["counts"]["high_probability"] >= 1
    assert "no buyer invented" in out["inference"]
    assert "never retail arbitrage" in out["note"]


def test_buyers_on_file_wholesale_only_scored():
    out = wholesale.wholesale_workflow(TEE, BUYERS)
    assert [b["name"] for b in out["buyers_on_file"]] == ["Queens Boutique"]
    assert out["buyers_on_file"][0]["probability_pct"] >= 65


def test_workflow_steps_and_pitch_draft_only():
    out = wholesale.wholesale_workflow(TEE, [])
    assert [s["step"] for s in out["steps"]] == [1, 2, 3, 4, 5, 6]
    assert "exact-text approval" in out["pitch_draft"]
    assert "Anthony Dickerson" in out["pitch_draft"]


def test_ui_handoff_rendered():
    assert "/wholesale" in APP
    assert "Wholesale &amp; franchise workflow" in APP
    assert "high-probability channels" in APP
    assert "Copy pitch draft" in APP
    assert "wholesale.inference" in APP


def test_concierge_wholesale_parser_node():
    script = f"""
import {{ parseCommand }} from {(REPO/'frontend/src/concierge.js').as_uri()!r};
const items=[{{id:'sd-1',title:'Radiate t-shirt',category:'tshirts',tags:['tee']}}];
const a=parseCommand('wholesale buyers for tee',items,[]);
const b=parseCommand('franchise buyers for tshirts',items,[]);
console.log(JSON.stringify({{a:a.action,id:a.id,b:b.action}}));
"""
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert '"a":"wholesale-match"' in out.stdout and '"b":"wholesale-match"' in out.stdout


def test_junk_store_category_does_not_poison_queries():
    junk = {**TEE, "category": "AI & Productivity Tools", "tags": []}
    qs = [q["query"] for q in wholesale.wholesale_queries(junk)]
    assert any("wholesale t-shirts" in q for q in qs)
    assert not any("Productivity" in q for q in qs)
    assert "Productivity" not in wholesale.pitch_draft(
        junk, wholesale.product_profile(junk))
