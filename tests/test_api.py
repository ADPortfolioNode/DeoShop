"""API tests — config, items, hustle ranking, possible sales, buyers.
Seed data is the repo's labelled demo data; nothing here invents a
listing, a buyer, or a comp.
"""

# --- Health ---


def test_health_names_deoshop(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["app"] == "DeoShop"
    assert r.json()["status"] == "ok"


# --- Config ---


def test_config_round_trip(client):
    cfg = client.get("/api/config").json()
    assert cfg["sources"]["facebook_marketplace"] is True
    assert cfg["seller"]["name"] == "Anthony Dickerson"
    r = client.post("/api/config", json={"fee_rate": 0.05})
    assert r.status_code == 200
    assert r.json()["fee_rate"] == 0.05
    # A partial post never drops the seller profile.
    assert r.json()["seller"]["name"] == "Anthony Dickerson"


def test_config_seller_profile_editable(client):
    r = client.post(
        "/api/config",
        json={"seller": {"linkedin": "https://www.linkedin.com/in/example"}},
    )
    assert r.json()["seller"]["linkedin"] == "https://www.linkedin.com/in/example"


# --- Items ---


def test_seed_items_are_enriched_with_pricing(client):
    items = client.get("/api/items").json()
    assert len(items) == 3
    free = next(i for i in items if i["id"] == "demo1")
    # Market $60 -> just below $59.00 (1% is $0.60, under the $1 floor);
    # requested $45 -> sale $59.00.
    assert free["sale_price"] == 59.00
    assert free["profit"] == 53.10  # 59.00 - 0 - 10% fees (5.90)
    assert free["roi"] is None
    assert free["roi_label"] == "free"
    assert free["gate"] == "free"


def test_item_crud(client):
    created = client.post(
        "/api/items",
        json={
            "title": "Test lamp",
            "buy_in": 0,
            "requested_price": 30,
            "market_max": 40,
            "location": "Queens, NY",
        },
    ).json()
    assert created["sale_price"] == 39.00  # just below $40 beats $30
    item_id = created["id"]
    got = client.get(f"/api/items/{item_id}").json()
    assert got["title"] == "Test lamp"
    updated = client.put(f"/api/items/{item_id}", json={"requested_price": 45}).json()
    assert updated["sale_price"] == 45.00  # requested now higher
    assert updated["requested_price"] == 45.00
    # Negotiated price changes the effective price, never the sale price.
    neg = client.put(f"/api/items/{item_id}", json={"negotiated_price": 42}).json()
    assert neg["sale_price"] == 45.00
    assert neg["effective_price"] == 42.00
    assert client.delete(f"/api/items/{item_id}").status_code == 200
    assert client.get(f"/api/items/{item_id}").status_code == 404


# --- Hustle ranking ---


def test_hustle_ranks_free_first_then_profit(client):
    ranked = client.get("/api/hustle").json()["items"]
    assert ranked[0]["id"] == "demo1"  # free item first
    assert ranked[0]["gate"] == "free"
    # demo3: $90 in, profit over $1,000 -> consider, ahead of demo2.
    assert ranked[1]["id"] == "demo3"
    assert ranked[1]["gate"] == "consider"
    assert ranked[1]["profit"] > 1000
    assert ranked[2]["id"] == "demo2"
    assert ranked[2]["gate"] == "needs free or higher profit"


def test_hustle_gate_flags_small_buy_in_without_big_profit(client):
    created = client.post(
        "/api/items",
        json={"title": "Small flip", "buy_in": 50, "requested_price": 200, "market_max": 200},
    ).json()
    assert created["gate"] == "needs free or higher profit"
    assert created["profit"] < 1000


# --- Possible sales ---


def test_possible_sales_come_only_from_recorded_comps(client):
    sales = client.get("/api/items/demo1/sales").json()
    assert len(sales["sales"]) == 2
    # Highest suggested first: sold $60 -> suggest $59.00.
    assert sales["sales"][0]["source"] == "Facebook Marketplace"
    assert sales["sales"][0]["evidence_sold_price"] == 60
    assert sales["sales"][0]["suggested_price"] == 59.00
    assert sales["summary"]["best_suggested_price"] == 59.00


def test_possible_sales_empty_without_comps(client):
    created = client.post(
        "/api/items",
        json={"title": "No comps yet", "buy_in": 0, "requested_price": 25},
    ).json()
    sales = client.get(f"/api/items/{created['id']}/sales").json()
    assert sales["sales"] == []
    assert sales["summary"]["count"] == 0


# --- Buyers (V1: recorded requests only, no invented buyers) ---


def test_find_buyers_records_request_and_invents_nothing(client):
    r = client.post("/api/items/demo1/find-buyers", json={"sources": ["ebay", "craigslist"]})
    assert r.status_code == 201
    body = r.json()
    assert body["request"]["status"] == "recorded"
    assert body["request"]["sources"] == ["ebay", "craigslist"]
    assert body["buyers"] == []  # no buyers invented
    assert "V2" in body["note"]


def test_find_buyers_defaults_to_enabled_sources(client):
    r = client.post("/api/items/demo1/find-buyers", json={})
    assert r.status_code == 201
    assert "facebook_marketplace" in r.json()["request"]["sources"]


def test_buyer_record_is_user_entered_only(client):
    r = client.post(
        "/api/items/demo1/buyers",
        json={"name": "Test Buyer", "contact": "buyer@example.com", "source": "eBay"},
    )
    assert r.status_code == 201
    body = client.get("/api/items/demo1/buyers").json()
    assert len(body["buyers"]) == 1
    assert body["buyers"][0]["name"] == "Test Buyer"


def test_missing_item_404s(client):
    assert client.get("/api/items/nope").status_code == 404
    assert client.get("/api/items/nope/sales").status_code == 404
    assert client.post("/api/items/nope/find-buyers", json={}).status_code == 404
