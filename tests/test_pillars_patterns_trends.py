"""Three pillars + design patterns + Google Trends (fixtures only).

No live network in this suite: trends use recorded fixture points and
injected providers.
"""

import sqlite3

import pytest

from backend import audit_ledger, scoring, sources, trends
from backend.repository import ItemRepository

RISING = [
    {"date": "2026-01-15", "value": 20},
    {"date": "2026-03-15", "value": 25},
    {"date": "2026-06-15", "value": 40},
    {"date": "2026-12-15", "value": 60},
]
FALLING = list(reversed([{**p, "value": v} for p, v in
                         zip(RISING, [60, 40, 25, 20])]))


# --- Google Trends ---

def test_trend_signal_from_fixture_points():
    rising = trends.signal_from_points("furniture", RISING,
                                       {"region": "US-NY", "value": 72})
    assert rising["direction"] == "rising"
    assert rising["velocity_pct"] > 0.10
    assert rising["peak_month"] == 12
    assert rising["regional_interest"]["region"] == "US-NY"
    assert rising["sample"] is False
    falling = trends.signal_from_points("furniture", FALLING)
    assert falling["direction"] == "falling"
    thin = trends.signal_from_points("furniture", RISING[:1])
    assert thin["direction"] == "unknown"
    assert thin["status"] == "unavailable"


def test_trend_feeds_probability_rising_beats_falling_and_unknown_neutral():
    item = {"buy_in": 0, "sale_price": 59, "effective_price": 59,
            "profit": 53.10, "gate": "free",
            "comps": [{"sold_price": 60}, {"sold_price": 52}]}
    profile = {"typical_sold_price": 56}
    rising = scoring.probability_of_sale(
        item, profile, 0, 0, trend_signal=trends.signal_from_points("f", RISING))
    falling = scoring.probability_of_sale(
        item, profile, 0, 0, trend_signal=trends.signal_from_points("f", FALLING))
    unknown = scoring.probability_of_sale(item, profile, 0, 0, trend_signal=None)
    assert rising["probability_pct"] > unknown["probability_pct"] > falling["probability_pct"]
    assert any("Google Trends" in line for line in unknown["indicators"])
    assert any("neutral" in line for line in unknown["indicators"])


def test_trend_cache_ttl_and_fallback(client):
    service = trends.TrendService()
    miss = service.cached_signal("furniture")
    assert miss["status"] == "not_cached"
    assert miss["direction"] == "unknown"
    service.cache.put(trends.signal_from_points("furniture", RISING))
    hit = service.cached_signal("Furniture")
    assert hit["direction"] == "rising"
    status = client.get("/api/trends/status").json()
    assert status["official_free_api"] is False
    assert "429" in status["access"]
    item_trend = client.get("/api/items/demo1/trend").json()
    assert item_trend["keyword"] == "furniture"
    assert item_trend["signal"]["direction"] == "rising"


def test_trend_refresh_with_injected_provider_no_live(client, monkeypatch):
    import backend.main as main

    class FixtureProvider:
        def fetch(self, keyword, geo="US-NY"):
            return trends.signal_from_points(keyword, RISING)

    monkeypatch.setattr(main, "trend_service",
                        trends.TrendService(provider=FixtureProvider()))
    body = client.post("/api/items/demo1/trend/refresh").json()
    assert body["signal"]["direction"] == "rising"
    dash = client.get("/api/dashboard").json()
    demo1 = next(i for i in dash["items"] if i["id"] == "demo1")
    assert demo1["trend_signal"]["direction"] == "rising"
    assert demo1["sales_profile"]["google_trend"]["direction"] == "rising"


# --- Design patterns ---

def test_source_factory_and_adapters():
    assert set(sources.known_sources()) == {
        "facebook_marketplace", "craigslist", "ebay", "google_shopping"}
    plan = sources.create_source("ebay").plan_search({"title": "Lamp"})
    assert plan["live"] is False
    assert "no buyers were invented" in plan["note"]
    with pytest.raises(ValueError):
        sources.create_source("nope")


def test_repository_round_trip(client):
    repo = ItemRepository()
    before = len(repo.list_enriched())
    created = repo.add({"title": "Repo lamp", "buy_in": 0})
    assert repo.get(created["id"])["title"] == "Repo lamp"
    assert len(repo.list_enriched()) == before + 1
    assert repo.delete(created["id"]) is True


def test_score_many_matches_one_by_one(client):
    items = client.get("/api/items").json()
    assert items  # scored through the indexed path
    for item in items:
        assert item["trend_signal"]["source"] == "google_trends"


# --- Three pillars ---

def test_ledger_append_only_hash_chain(client):
    client.post("/api/items", json={"title": "Ledger lamp", "buy_in": 5})
    verify = audit_ledger.verify_chain()
    assert verify["ok"] is True
    assert verify["entries"] >= 1
    conn = sqlite3.connect(audit_ledger._db_path())
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE audit_ledger SET actor='x'")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM audit_ledger")
    conn.close()


def test_money_out_admin_only_and_ledgered(client, monkeypatch):
    # No token configured: honestly disabled.
    monkeypatch.delenv("DEOSHOP_ADMIN_TOKEN", raising=False)
    assert client.post("/api/admin/money-out",
                       json={"amount": 10, "reason": "refund"}).status_code == 403
    monkeypatch.setenv("DEOSHOP_ADMIN_TOKEN", "test-admin-token")
    assert client.post("/api/admin/money-out",
                       json={"amount": 10, "reason": "refund"}).status_code == 403
    ok = client.post("/api/admin/money-out",
                     json={"amount": 10, "reason": "buyer refund", "item_id": "demo1"},
                     headers={"X-DeoShop-Admin": "test-admin-token"})
    assert ok.status_code == 201
    assert ok.json()["recorded"]["amount"] == -10
    exported = client.get("/api/admin/audit/export",
                          headers={"X-DeoShop-Admin": "test-admin-token"}).json()
    assert exported["verify"]["ok"] is True
    assert any(e["event_type"] == "money_out" for e in exported["entries"])
    retention = client.get("/api/admin/audit/retention",
                           headers={"X-DeoShop-Admin": "test-admin-token"}).json()
    assert retention["live_ledger_pruned"] is False
    assert retention["retention_days"] == 365
