"""DeoShop is retail online products, not real estate (Deo, 2026-12-18).

Home is the ConciergeShopper retail dashboard. Counts derive from the
seed files actually on disk — never a hardcoded literal.
"""

import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SEED = REPO / "data" / "seed"


def _seed_items():
    return json.loads((SEED / "items.json").read_text())


def test_dashboard_counts_derive_from_seed(client):
    items = _seed_items()
    dash = client.get("/api/dashboard").json()
    assert dash["counts"]["items"] == len(items)
    assert dash["counts"]["free_items"] == sum(1 for i in items if not i["buy_in"])
    assert dash["counts"]["demo_items"] == sum(1 for i in items if i.get("seed"))
    assert dash["totals"]["buy_in_total"] == sum(i["buy_in"] for i in items)
    # Ranked free first, matching the Hustle Concierge order.
    assert [i["id"] for i in dash["items"]] == [
        i["id"] for i in client.get("/api/hustle").json()["items"]
    ]
    assert dash["best"]["id"] == dash["items"][0]["id"]


def test_dashboard_profit_total_matches_items(client):
    dash = client.get("/api/dashboard").json()
    priced = [i for i in dash["items"] if i["profit"] is not None]
    assert dash["totals"]["profit_potential"] == round(
        sum(i["profit"] for i in priced), 2
    )


def test_add_product_lands_on_dashboard(client):
    before = client.get("/api/dashboard").json()["counts"]["items"]
    created = client.post(
        "/api/items",
        json={
            "title": "Free desk lamp",
            "category": "Home",
            "condition": "Works",
            "location": "Queens, NY",
            "source": "Craigslist free section",
            "buy_in": 0,
            "requested_price": 25,
            "market_max": 30,
            "photos": ["https://example.com/lamp.jpg"],
            "estimated_days_to_return": 5,
        },
    )
    assert created.status_code == 201
    dash = client.get("/api/dashboard").json()
    assert dash["counts"]["items"] == before + 1
    assert any(i["title"] == "Free desk lamp" for i in dash["items"])


def test_no_real_estate_routes(client):
    for path in (
        "/api/flip/dashboard",
        "/api/flip/apis",
        "/api/properties",
        "/api/property-buyers",
    ):
        assert client.get(path).status_code == 404, path


def test_no_real_estate_files_or_copy():
    for gone in (
        "backend/flip.py",
        "backend/property_apis.py",
        "tests/test_flip.py",
        "data/seed/properties.json",
        "data/seed/property_buyers.json",
    ):
        assert not (REPO / gone).exists(), gone
    app = (REPO / "frontend/src/App.jsx").read_text()
    assert "Retail online products" in app
    assert "Your shop" in app
    for banned in ("Flip dashboard", "property", "Rental", "RentCast"):
        assert banned not in app, banned
    readme = (REPO / "README.md").read_text()
    assert "Retail online products" in readme
    assert "Flip Property" not in readme


def test_probability_scoring_from_recorded_sales(client):
    dash = client.get("/api/dashboard").json()
    for item in dash["items"]:
        assert 5 <= item["probability_pct"] <= 95
        assert item["rating"].endswith("chance")
        assert item["sales_profile"]["recorded_sales"] >= 1
        assert item["purchase_price"] == item["buy_in"]
        if item["profit"] is not None:
            assert item["likely_profit"] == round(
                item["profit"] * item["probability_pct"] / 100, 2
            )
    assert dash["totals"]["likely_profit"] == round(
        sum(i["likely_profit"] for i in dash["items"]), 2
    )


def test_buyer_matching_ranks_spread_over_purchase_price(client):
    # demo2: buy-in $40, fee 10% -> break-even buyer price $44.44.
    client.post("/api/items/demo2/buyers", json={
        "name": "Low Buyer", "max_price": 40, "wants": ["Electronics"],
        "location": "Brooklyn, NY",
    })
    client.post("/api/items/demo2/buyers", json={
        "name": "High Buyer", "max_price": 160, "wants": ["Electronics"],
        "location": "Brooklyn, NY",
    })
    body = client.get("/api/items/demo2/buyers").json()
    assert body["purchase_price"] == 40
    assert body["break_even_buyer_price"] == 44.44
    names = [b["name"] for b in body["buyers"]]
    assert names == ["High Buyer", "Low Buyer"]  # ranked by spread
    high, low = body["buyers"]
    assert high["pays_more"] is True
    assert high["spread_if_top_price"] == 104.0  # 160 - 40 - 16 fees
    assert "keep the difference" in high["match_label"]
    assert low["pays_more"] is False
    assert 5 <= high["probability_pct"] <= 95
