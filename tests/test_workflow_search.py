"""Workflow search (Deo 2026-12-18): one search, whole flow.

Catalog + salepoints + scoring ranked by keep. Fixture fetcher, no
live calls; blocked channels keep honest badges, never a guessed keep.
"""

import json

from backend import salepoints, workflow

OFFERUP_PAGE = """<html><script id="__NEXT_DATA__" type="application/json">%s</script></html>""" % json.dumps({
    "props": {"pageProps": {"searchFeedResponse": {"looseTiles": [
        {"listing": {"listingId": "aaa", "title": "Wooden bookshelf", "price": "60", "locationName": "Queens, NY"}},
        {"listing": {"listingId": "bbb", "title": "Oak bookshelf", "price": "40", "locationName": "Brooklyn, NY"}},
    ]}}}
})
POSHMARK_PAGE = '<a href="/listing/Wooden-Bookshelf-6b25bd1d1ae1adb9f1cfda50"><div>$30</div></a>'


def fixture_fetcher(url):
    if "offerup.com" in url:
        return OFFERUP_PAGE
    if "poshmark.com" in url:
        return POSHMARK_PAGE
    raise AssertionError(f"unexpected live fetch: {url}")


def test_match_catalog_every_word_ranked_by_likely():
    items = [
        {"id": "a", "title": "Wooden bookshelf", "tags": ["wood"], "likely_profit": 10},
        {"id": "b", "title": "Wooden chair", "likely_profit": 99},
        {"id": "c", "title": "Bookshelf", "description": "solid wooden", "likely_profit": 50},
    ]
    matched = workflow.match_catalog(items, "wooden bookshelf")
    assert [i["id"] for i in matched] == ["c", "a"]
    assert workflow.match_catalog(items, "  ") == []


def test_rank_by_keep_priced_first_unpriced_honest_last():
    result = salepoints.SalepointService(fetcher=fixture_fetcher).search("wooden bookshelf", 0)
    ranked = workflow.rank_by_keep(
        [{"id": "x", "title": "My shelf", "likely_profit": 5, "probability_pct": 50,
          "sale_price": 20, "comps": []}], result)
    keeps = [r["keep"] for r in ranked if r["keep"] is not None]
    assert keeps == sorted(keeps, reverse=True)
    assert ranked[0]["label"] == "OfferUp"  # median $50, lowest fee
    ebay = next(r for r in ranked if r["key"] == "ebay")
    assert ebay["keep"] is None and ebay["status"] == "needs_key"
    assert all(r["keep"] is None for r in ranked[len(keeps):])


def test_workflow_endpoint_runs_whole_flow(client, monkeypatch):
    import backend.main as main

    monkeypatch.setattr(main, "salepoint_service",
                        salepoints.SalepointService(fetcher=fixture_fetcher))
    res = client.post("/api/workflow/search",
                      json={"query": "wooden bookshelf", "buy_in": 0})
    assert res.status_code == 200
    body = res.json()
    assert [s["label"] for s in body["steps"]] == [
        "Search your shop", "Search where it sells",
        "Score the chance it sells", "Rank by what you keep"]
    assert all(s["status"] == "done" for s in body["steps"])
    # Seed catalog match, scored with the fresh salepoint evidence.
    assert body["catalog_matches"], "seed bookshelf should match"
    assert body["catalog_matches"][0]["probability_pct"] is not None
    assert body["salepoints"]["evidence"]["listings_found"] == 3
    assert body["ranked_by_keep"][0]["keep"] is not None
    assert "best keep" in body["verdict"]
    assert "not sold prices" in body["note"]


def test_workflow_endpoint_no_match_no_dead_end(client, monkeypatch):
    import backend.main as main

    monkeypatch.setattr(main, "salepoint_service",
                        salepoints.SalepointService(fetcher=fixture_fetcher))
    body = client.post("/api/workflow/search",
                       json={"query": "zzzqqq nonexistent", "buy_in": 10}).json()
    assert body["catalog_matches"] == []
    assert "add it" in body["verdict"]
    assert body["ranked_by_keep"]  # channels still listed, honest badges
    assert client.post("/api/workflow/search", json={"query": " "}).status_code == 400


def test_workflow_ui_prominent_plain_steps():
    from pathlib import Path

    app = Path("frontend/src/App.jsx").read_text()
    css = Path("frontend/src/app.css").read_text()
    assert "What are you selling?" in app
    assert "Search it all" in app
    assert "/api/workflow/search" in app
    for label in ["Search your shop", "Search where it sells",
                  "Score the chance it sells", "Rank by what you keep"]:
        assert label in app
    assert "ranked by what you keep" in app
    assert ".workflow-search" in css and ".workflow-step.done" in css


def test_every_checkbox_and_toggle_wired():
    """Denise checkbox audit (Deo 2026-12-18): every checkbox/toggle
    in the UI must change state and take effect. Rendered walk clicked
    all 4 Config source checkboxes (state flipped, Save persisted via
    /api/config, restored) and category/tag/Free-only chips (count
    3->1->3). This test pins the wiring so it cannot silently break."""
    from pathlib import Path

    app = Path("frontend/src/App.jsx").read_text()
    # Config source checkboxes: controlled + onChange writes draft.
    assert 'type="checkbox" checked={v}' in app
    assert "onChange={(e) => setSource(k, e.target.checked)}" in app
    # Toggle chips: category/tag toggle off on second tap, Free only flips.
    assert 'cat.setCategory(cat.category === c.name ? "" : c.name)' in app
    assert 'cat.setTag(cat.tag === t.name ? "" : t.name)' in app
    assert "cat.setFreeOnly(!cat.freeOnly)" in app


def test_config_checkbox_save_roundtrip(client):
    cfg = client.get("/api/config").json()
    first = next(iter(cfg["sources"]))
    cfg["sources"][first] = not cfg["sources"][first]
    saved = client.post("/api/config", json=cfg).json()
    assert saved["sources"][first] == cfg["sources"][first]
    assert client.get("/api/config").json()["sources"][first] == cfg["sources"][first]
