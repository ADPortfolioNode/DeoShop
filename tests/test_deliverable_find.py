"""Online deliverable flip goods (Deo 2026-12-19).

Hit Find: live listings searched, flippable auto-added (upsert, never
duplicates), realtime place/item events for the radar, click detail.
Fixture fetcher, no live calls; blocked channels honest, never faked.
"""

import json
from pathlib import Path

from backend import deliverable, salepoints, store

OFFERUP_PAGE = """<html><script id="__NEXT_DATA__" type="application/json">%s</script></html>""" % json.dumps({
    "props": {"pageProps": {"searchFeedResponse": {"looseTiles": [
        {"listing": {"listingId": "cheap1", "title": "Wooden bookshelf",
                     "price": "20", "locationName": "Queens, NY"}},
        {"listing": {"listingId": "mid1", "title": "Oak bookshelf",
                     "price": "55", "locationName": "Brooklyn, NY"}},
        {"listing": {"listingId": "dear1", "title": "Designer bookshelf",
                     "price": "200", "locationName": "Bronx, NY"}},
    ]}}}
})
POSHMARK_PAGE = '<a href="/listing/Wooden-Bookshelf-6b25bd1d1ae1adb9f1cfda50"><div>$60</div></a>'


def fixture_fetcher(url):
    if "offerup.com" in url:
        return OFFERUP_PAGE
    if "poshmark.com" in url:
        return POSHMARK_PAGE
    raise AssertionError(f"unexpected live fetch: {url}")


def service():
    return salepoints.SalepointService(fetcher=fixture_fetcher)


def test_find_auto_adds_only_flippable():
    before = len(store.list_items())
    result = deliverable.find(service(), "wooden bookshelf")
    # Best resale: OfferUp median $55, keep free ~$47.91. $20 listing
    # keeps ~$27.91 (flippable); $55/$200/$60 listings do not.
    assert result["listings_found"] == 4
    assert [f["title"] for f in result["flippable"]] == ["Wooden bookshelf"]
    assert result["counts"] == {"added": 1, "updated": 0, "unchanged": 0}
    assert len(store.list_items()) == before + 1
    item = result["items"][0]
    assert item["buy_in"] == 20
    assert item["location"] == "Queens, NY"
    assert item["meta"]["source_system"] == "deliverable_find"
    assert item["meta"]["listing_url"].endswith("/cheap1")
    assert item["meta"]["price_kind"] == "asking"
    assert "deliverable" in item["tags"]


def test_find_again_never_duplicates_and_preserves_notes():
    first = deliverable.find(service(), "wooden bookshelf")
    item_id = first["items"][0]["id"]
    store.update_item(item_id, {"notes": "call seller Saturday"})
    second = deliverable.find(service(), "wooden bookshelf")
    assert second["counts"]["added"] == 0
    assert second["items"][0]["id"] == item_id
    assert store.get_item(item_id)["notes"] == "call seller Saturday"
    keys = [i["meta"]["listing_key"] for i in store.list_items()
            if isinstance(i.get("meta"), dict) and i["meta"].get("listing_key")]
    assert len(keys) == len(set(keys))


def test_max_price_filters_auto_add():
    result = deliverable.find(service(), "wooden bookshelf", max_price=10)
    assert result["flippable"] == []
    assert result["counts"]["added"] == 0
    assert "none leaves keep" in result["verdict"]


def test_events_stream_places_items_steps_with_delays():
    result = deliverable.find(service(), "wooden bookshelf")
    kinds = [e["kind"] for e in result["events"]]
    assert kinds[0] == "step" and kinds[-1] == "step"
    assert "place" in kinds and "item" in kinds and "channel" in kinds
    place = next(e for e in result["events"] if e["kind"] == "place")
    assert place["label"] == "Queens, NY"
    item = next(e for e in result["events"] if e["kind"] == "item")
    assert item["keep_estimate"] > 0 and "keep about" in item["detail"]
    delays = [e["delay_ms"] for e in result["events"]]
    assert delays == sorted(delays)
    # Blocked/needs-key channels: honest, no invented price.
    ebay = next(c for c in result["channels"] if c["key"] == "ebay")
    assert ebay["status"] == "needs_key" and ebay["asking_median"] is None
    fb = next(c for c in result["channels"]
              if c["key"] == "facebook_marketplace")
    assert fb["status"] == "login_walled" and fb["listings"] == []


def test_deliverable_endpoint_scored_items_click_detail(client, monkeypatch):
    import backend.main as main

    monkeypatch.setattr(main, "salepoint_service", service())
    res = client.post("/api/deliverable/find",
                      json={"query": "wooden bookshelf"})
    assert res.status_code == 200
    body = res.json()
    assert body["counts"]["added"] == 1
    assert body["items"][0]["probability_pct"] is not None
    assert body["items"][0]["likely_profit"] is not None
    # Click-through detail endpoint serves the auto-added item.
    detail = client.get(f"/api/items/{body['items'][0]['id']}")
    assert detail.status_code == 200
    assert detail.json()["meta"]["listing_url"].endswith("/cheap1")
    assert client.post("/api/deliverable/find",
                       json={"query": " "}).status_code == 400
    assert client.post("/api/deliverable/find",
                       json={"query": "x", "max_price": -1}).status_code == 400


def test_deliverable_ui_radar_animation_and_click():
    app = Path("frontend/src/App.jsx").read_text()
    css = Path("frontend/src/app.css").read_text()
    assert "Find online goods to flip — added automatically" in app
    assert "radar-sweep" in app and "radar-blip" in app
    assert "places and" in app and "tap any item for details" in app.lower()
    assert "DELIVERABLE FIND" in app
    assert "Open the listing" in app
    assert "@keyframes radar-spin" in css
    assert "@keyframes blip-pop" in css
    assert "prefers-reduced-motion" in css
