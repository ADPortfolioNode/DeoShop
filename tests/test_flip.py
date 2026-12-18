"""Flip dashboard tests — purchase price first, keep the difference.

Seed properties/buyers are SAMPLE-labelled; math expectations are
computed by hand from the seed numbers, never copied from output.
"""

from backend import flip, property_apis


def test_dashboard_counts_come_from_seed_files(client):
    d = client.get("/api/flip/dashboard").json()
    assert d["counts"]["properties"] == 3
    assert d["counts"]["buyers"] == 3
    assert d["counts"]["sample_properties"] == 3
    assert "purchase price" in d["rule"]


def test_flip_math_difference_kept():
    prop = {
        "purchase_price": 385000, "closing_costs_buy": 9000, "repairs": 35000,
        "carrying_monthly": 2400, "hold_months": 6,
        "target_buyer_price": 525000, "sell_fee_rate": 0.06,
        "target_profit": 50000,
    }
    f = flip.flip_math(prop)
    # cash in 385000+9000+35000+14400 = 443400; sell fees 31500;
    # all-in 474900; kept 525000-474900 = 50100.
    assert f["cash_in"] == 443400
    assert f["all_in_cost"] == 474900
    assert f["difference_kept"] == 50100
    assert f["roi"] == round(50100 / 443400, 4)
    assert f["verdict"] == "workable flip"
    # break-even: 443400 / 0.94
    assert f["break_even_buyer_price"] == round(443400 / 0.94, 2)
    # max purchase for $50k kept: 525000-31500-9000-35000-14400-50000
    assert f["max_purchase_for_target"] == 385100


def test_flip_math_without_buyer_price_is_honest():
    f = flip.flip_math({"purchase_price": 100000})
    assert f["difference_kept"] is None
    assert f["verdict"] == "needs a buyer price"


def test_rental_math():
    r = flip.rental_math({
        "purchase_price": 310000, "closing_costs_buy": 7500, "repairs": 18000,
        "monthly_rent": 2650, "monthly_expenses": 1400, "vacancy_rate": 0.05,
    })
    # effective rent 2517.50 - 1400 = 1117.50/month
    assert r["cash_left_monthly"] == 1117.50
    assert r["cash_left_yearly"] == 13410.00
    assert r["yield_on_cash_in"] == round(13410 / 335500, 4)


def test_buyer_matching_ranks_who_pays_more(client):
    res = client.get("/api/properties/sample-flip-1/buyers").json()
    buyers = res["buyers"]
    # Buyer A top 540k clears break-even ~471,702 and matches Hollis.
    assert buyers[0]["id"] == "sample-buyer-1"
    assert buyers[0]["pays_more_than_all_in"] is True
    # spread at top: 540000 - 32400 fees - 443400 cash in = 64200
    assert buyers[0]["spread_if_top_price"] == 64200
    # Buyer B top 420k is below break-even — honestly last-ish, marked.
    b = next(x for x in buyers if x["id"] == "sample-buyer-2")
    assert b["pays_more_than_all_in"] is False
    assert "Below break-even" in b["match_label"]


def test_property_crud_and_calc_preview(client):
    calc = client.post("/api/flip/calc", json={
        "address": "1 Test St", "purchase_price": 200000,
        "target_buyer_price": 300000, "sell_fee_rate": 0.06,
        "hold_months": 4,
    }).json()
    assert calc["flip"]["difference_kept"] == 300000 - 18000 - 200000
    created = client.post("/api/properties", json={
        "address": "1 Test St, Hollis", "area": "Hollis",
        "purchase_price": 200000, "target_buyer_price": 300000,
    }).json()
    assert created["seed"] is False
    pid = created["id"]
    updated = client.put(f"/api/properties/{pid}", json={"purchase_price": 190000}).json()
    assert updated["flip"]["purchase_price"] == 190000
    assert client.delete(f"/api/properties/{pid}").status_code == 200
    assert client.get(f"/api/properties/{pid}").status_code == 404


def test_buyer_crud(client):
    created = client.post("/api/property-buyers", json={
        "name": "Real Buyer", "max_price": 600000, "areas": ["Hollis"],
    }).json()
    assert created["seed"] is False
    assert client.delete(f"/api/property-buyers/{created['id']}").status_code == 200


def test_api_catalog_honest_key_status(client, monkeypatch):
    monkeypatch.delenv("RENTCAST_API_KEY", raising=False)
    apis = client.get("/api/flip/apis").json()["apis"]
    by_name = {a["name"]: a for a in apis}
    assert by_name["OpenStreetMap Nominatim"]["ready"] is True
    assert by_name["NYC Open Data — PLUTO"]["ready"] is True
    rentcast = by_name["RentCast"]
    assert rentcast["ready"] is False
    assert "RENTCAST_API_KEY" in rentcast["status"]
    # Only env-var NAMES are shown, never a key value field.
    assert all("key_value" not in a and "secret" not in a for a in apis)


def test_lookup_uses_keyless_sources_and_reports_each():
    def fake_fetch(url):
        if "nominatim" in url:
            return [{"display_name": "1 Test St, Hollis", "lat": "40.7", "lon": "-73.7"}]
        if "census" in url:
            return {"result": {"addressMatches": [{
                "matchedAddress": "1 TEST ST", "coordinates": {"x": -73.7, "y": 40.7},
                "addressComponents": {"zip": "11423"},
            }]}}
        return [{"address": "1 TEST STREET", "borough": "QN", "yearbuilt": "1950"}]

    out = property_apis.lookup_address("1 Test St, Hollis, NY", fetch=fake_fetch)
    assert out["sources"]["nominatim"]["status"] == "found"
    assert out["sources"]["census_geocoder"]["zip"] == "11423"
    assert out["sources"]["nyc_pluto"]["rows"][0]["yearbuilt"] == "1950"


def test_lookup_failure_is_named_not_invented():
    def boom(url):
        raise RuntimeError("network down")

    out = property_apis.lookup_address("1 Test St", fetch=boom)
    for src in out["sources"].values():
        assert src["status"] == "error"
        assert "network down" in src["error"]
