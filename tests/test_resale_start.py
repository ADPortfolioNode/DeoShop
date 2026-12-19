"""Highest-resale start board (Deo 2026-12-18): fixture tests.

Craigslist + Facebook Marketplace are named start sources with
hand-open links and honest badges (CL feed 403 / JS-only, FB
login-walled, verified 2026-12-18) — never scraped, never faked.
Paste-a-listing scores against live-source evidence; the board
ranks highest keep first, free/cheap buy-in wins ties.
"""

import json

from backend import resale, salepoints


def _page(tiles):
    return ('<html><script id="__NEXT_DATA__" type="application/json">%s'
            "</script></html>") % json.dumps(
        {"props": {"pageProps": {"searchFeedResponse": {"looseTiles": tiles}}}})


def fixture_fetcher(url):
    if "offerup.com" in url:
        return _page([
            {"listing": {"listingId": "a1", "title": "Wooden dresser",
                         "price": "20", "locationName": "Queens, NY"}},
            {"listing": {"listingId": "a2", "title": "Oak dresser",
                         "price": "100", "locationName": "Brooklyn, NY"}},
            {"listing": {"listingId": "a3", "title": "Pine dresser",
                         "price": "60", "locationName": "Bronx, NY"}},
        ])
    if "poshmark.com" in url:
        return '<a href="/listing/Dresser-6b25bd1d1ae1adb9f1cfda50"><div>$80</div></a>'
    raise AssertionError(f"unexpected live fetch: {url}")


def service():
    return salepoints.SalepointService(fetcher=fixture_fetcher)


def test_start_sources_cl_fb_honest_hand_links():
    sources = resale.start_sources("dresser")
    assert [s["label"] for s in sources] == ["Craigslist", "Facebook Marketplace"]
    assert all(s["badge"] == "OPEN BY HAND" for s in sources)
    assert "craigslist.org/search/zip" in sources[0]["free_url"]
    assert "query=dresser" in sources[0]["search_url"]
    assert "facebook.com/marketplace" in sources[1]["search_url"]
    assert "never signs in" in sources[1]["note"]


def test_board_cached_only_until_refresh():
    svc = service()
    empty = resale.board(svc, refresh=False)
    assert empty["opportunities"] == []
    assert all(c["status"] == "not_searched" for c in empty["categories"])
    live = resale.board(svc, refresh=True)
    assert live["opportunities"]
    keeps = [r["keep_estimate"] for r in live["opportunities"]
             if r["keep_estimate"] is not None]
    assert keeps == sorted(keeps, reverse=True)
    # Cheapest listing of a category carries the highest keep.
    assert live["opportunities"][0]["asking_price"] == 20.0


def test_rank_free_cheap_wins_ties():
    rows = [
        {"title": "B", "asking_price": 50.0, "keep_estimate": 30.0},
        {"title": "A", "asking_price": 0.0, "keep_estimate": 30.0},
        {"title": "C", "asking_price": 10.0, "keep_estimate": None},
    ]
    ranked = resale.rank_opportunities(rows)
    assert [r["title"] for r in ranked] == ["A", "B", "C"]


def test_paste_scores_and_persists_ranked():
    svc = service()
    out = resale.score_paste(svc, "craigslist", "Wooden dresser", 0,
                             "https://newyork.craigslist.org/x")
    assert out["paste"]["keep_estimate"] > 0
    assert "Worth grabbing" in out["paste"]["verdict"]
    assert out["ranked_pastes"][0]["source_label"] == "Craigslist"
    pricey = resale.score_paste(svc, "facebook_marketplace",
                                "Wooden dresser", 500)
    assert pricey["paste"]["keep_estimate"] < 0
    assert "Skip it" in pricey["paste"]["verdict"]
    # Free find ranks above the pricey one.
    assert resale.list_pastes()[0]["asking_price"] == 0.0
    assert resale.delete_paste(out["paste"]["id"]) is True
    assert resale.delete_paste("missing") is False


def test_resale_endpoints(client, monkeypatch):
    from backend import main
    monkeypatch.setattr(main, "salepoint_service", service())
    board = client.get("/api/resale/board").json()
    assert board["start_sources"][0]["label"] == "Craigslist"
    assert board["opportunities"] == []
    live = client.post("/api/resale/board/refresh").json()
    assert live["opportunities"]
    pasted = client.post("/api/resale/paste", json={
        "source": "facebook_marketplace", "title": "Wooden dresser",
        "price": 0}).json()
    assert pasted["paste"]["keep_estimate"] > 0
    assert client.post("/api/resale/paste",
                       json={"title": "  "}).status_code == 400
    pid = pasted["paste"]["id"]
    assert client.delete(f"/api/resale/paste/{pid}").status_code == 200
    assert client.delete(f"/api/resale/paste/{pid}").status_code == 404


def test_home_starts_with_resale_board():
    from pathlib import Path
    app = (Path(__file__).parent.parent / "frontend/src/App.jsx").read_text()
    assert "Highest resale value — start here" in app
    assert "Paste a find" in app and "Score this listing" in app
    assert app.index("<ResaleStart />") < app.index("<WorkflowSearch")
