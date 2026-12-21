"""Deo 2026-12-20: government auction purchase side in DeoShop.
GovAuctions/GSA lots in Find items, sold comps, likely keep, plain
bid ceiling, Trends cardinal, no bidding automation."""
from pathlib import Path

from backend import govauctions

APP = (Path(__file__).parent.parent / "frontend/src/App.jsx").read_text()


def _fetcher(path, params):
    if path == "/listings":
        return {"data": [
            {"id": "lot-1", "title": "Toyota forklift", "category": "vehicles",
             "current_bid": 400, "buyers_premium_pct": 10,
             "location": "Jamaica", "state": "NY",
             "ends_at": "2026-12-28", "seller": "GSA Auctions",
             "source_url": "https://example.gov/lot-1"},
            {"id": "lot-2", "title": "Toyota forklift parts",
             "current_bid": 900, "location": "Albany", "state": "NY",
             "source_url": "https://example.gov/lot-2"},
        ]}
    if path == "/comps":
        return {"range": {"p25": 700, "median": 1000, "p75": 1400,
                          "count": 42, "confidence": "high"},
                "scope": "state"}
    raise AssertionError(path)


def test_search_scores_likely_keep_and_bid_ceiling():
    svc = govauctions.GovAuctionsService(fetcher=_fetcher, api_key="test-key")
    trend = {"direction": "rising", "velocity_pct": 0.2,
             "status": "ok", "note": "rising"}
    res = svc.search("forklift", state="NY", fee_rate=0.10,
                     trend_signal=trend)
    assert res["listings_status"] == "live"
    assert res["comps"]["median"] == 1000
    lot = res["lots"][0]
    assert lot["id"] == "lot-1"  # best flip score first
    assert lot["effective_bid"] == 440.0  # premium included
    assert lot["bid_ceiling"] == 600.0  # 1000*(1-.10-.30)
    assert lot["likely_keep"] == 460.0  # 900-440
    assert lot["flip_score"] > 50
    assert lot["trend_cardinal"]["direction"] == "rising"
    assert lot["trend_cardinal"]["region"] == "US-NY"
    assert "never bids" in res["note"]


def test_no_key_comps_needs_key_no_ceiling_guessed():
    svc = govauctions.GovAuctionsService(fetcher=_fetcher, api_key="")
    res = svc.search("forklift")
    assert res["comps_status"] == "needs_key"
    assert res["comps"] is None
    assert all(l["bid_ceiling"] is None for l in res["lots"])
    assert "no bid ceiling guessed" in res["lots"][0]["verdict"]
    status = svc.status()
    assert status["key_configured"] is False
    assert "GOVAUCTIONS_API_KEY" in status["comps"]
    assert "No bidding automation" in status["bidding"]


def test_max_bid_filter_and_unavailable_honest():
    svc = govauctions.GovAuctionsService(fetcher=_fetcher, api_key="k")
    assert svc.search("forklift", max_bid=500)["count"] == 1

    def boom(path, params):
        raise OSError("down")
    down = govauctions.GovAuctionsService(fetcher=boom, api_key="")
    res = down.search("forklift")
    assert res["listings_status"] == "unavailable"
    assert res["lots"] == []


def test_endpoint_and_status(client, monkeypatch):
    from backend import main
    monkeypatch.setattr(main, "govauction_service",
                        govauctions.GovAuctionsService(
                            fetcher=_fetcher, api_key="test-key"))
    status = client.get("/api/govauctions/status").json()
    assert status["key_configured"] is True
    res = client.post("/api/govauctions/search",
                      json={"query": "forklift", "state": "NY"}).json()
    assert res["count"] == 2
    assert res["lots"][0]["bid_ceiling"] == 600.0
    bad = client.post("/api/govauctions/search", json={"query": "  "})
    assert bad.status_code == 400


def test_frontend_gov_auctions_in_step1():
    step1 = APP.split('aria-label="Step 1 find items"')[1].split(
        'aria-label="Step 2')[0]
    assert step1.index("ProductLoader") < step1.index("GovAuctions")
    assert step1.index("GovAuctions") < step1.index("Your products")
    assert "Government auctions — buy surplus, flip it" in APP
    assert "Search government auctions" in APP
    assert "/api/govauctions/search" in APP
    assert "Bid ceiling" in APP
    assert "likely keep" in APP
    assert "Sold comps" in APP
    assert "Google Trends cardinal" in APP
    assert "Bid by hand at source" in APP
    assert "DeoShop never bids for you" in APP
    assert "GSA SURPLUS" in APP
