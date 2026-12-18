"""Real-world salepoints (Deo 2026-12-18): fixture tests, no live calls.

Live channels verified by hand 2026-12-18: OfferUp + Poshmark public
search answer with real asking prices; eBay/Mercari/Craigslist/Etsy
403, Walmart 412, Facebook login-walled. Fixtures mirror those shapes.
"""

import json
import urllib.error

from backend import salepoints, scoring

OFFERUP_PAGE = """<html><script id="__NEXT_DATA__" type="application/json">%s</script></html>""" % json.dumps({
    "props": {"pageProps": {"searchFeedResponse": {"looseTiles": [
        {"listing": {"listingId": "aaa", "title": "Wooden bookshelf", "price": "60", "locationName": "Queens, NY"}},
        {"listing": {"listingId": "bbb", "title": "Oak bookshelf", "price": "45.00", "locationName": "Brooklyn, NY"}},
        {"listing": {"listingId": "aaa", "title": "Wooden bookshelf", "price": "60", "locationName": "Queens, NY"}},
        {"listing": {"listingId": "ccc", "title": "Free shelf", "price": "0", "locationName": "Queens, NY"}},
    ]}}}
})

POSHMARK_PAGE = """
<a href="/listing/Nike-Shoes-Black-6b25bd1d1ae1adb9f1cfda50"><div>$52</div></a>
<a href="/listing/Nike-Shoes-Black-6b25bd1d1ae1adb9f1cfda50"><div>$52</div></a>
<a href="/listing/Men-Nike-Shoes-6b25b77ebbf96105177e5496"><div>$30</div></a>
"""


def fixture_fetcher(url):
    if "offerup.com" in url:
        return OFFERUP_PAGE
    if "poshmark.com" in url:
        return POSHMARK_PAGE
    raise AssertionError(f"unexpected live fetch: {url}")


def test_parse_offerup_dedupes_and_drops_zero():
    listings = salepoints.parse_offerup(OFFERUP_PAGE)
    assert [l["price"] for l in listings] == [60.0, 45.0]
    assert listings[0]["price_kind"] == "asking"
    assert listings[0]["url"] == "https://offerup.com/item/detail/aaa"
    assert listings[0]["place"] == "Queens, NY"


def test_parse_poshmark_dedupes_and_titles_from_slug():
    listings = salepoints.parse_poshmark(POSHMARK_PAGE)
    assert [l["price"] for l in listings] == [52.0, 30.0]
    assert listings[0]["title"] == "Nike Shoes Black"
    assert listings[0]["url"].startswith("https://poshmark.com/listing/")


def test_directory_honest_status_no_network():
    result = salepoints.directory("wooden bookshelf", buy_in=0)
    by_key = {c["key"]: c for c in result["channels"]}
    assert by_key["offerup"]["status"] == "not_searched"
    assert by_key["ebay"]["status"] == "needs_key"
    assert "API key" in by_key["ebay"]["note"]
    assert by_key["facebook_marketplace"]["status"] == "login_walled"
    assert by_key["mercari"]["status"] == "blocked"
    # Blocked channels never carry a price.
    for key in ("ebay", "mercari", "craigslist", "etsy", "walmart"):
        assert by_key[key]["listings"] == []
        assert by_key[key]["asking_median"] is None
        assert by_key[key]["search_url"].startswith("https://")
    assert result["evidence"]["listings_found"] == 0


def test_search_live_evidence_net_keep_and_best_channel():
    service = salepoints.SalepointService(fetcher=fixture_fetcher)
    result = service.search("wooden bookshelf", buy_in=10)
    by_key = {c["key"]: c for c in result["channels"]}
    assert by_key["offerup"]["status"] == "live"
    assert by_key["offerup"]["asking_median"] == 52.5
    # 52.5 - 12.9% fee - 10 buy-in = 35.73
    assert by_key["offerup"]["net_keep_at_median"] == 35.73
    assert by_key["poshmark"]["asking_median"] == 41.0
    assert by_key["poshmark"]["net_keep_at_median"] == 22.8  # 41 - 20% - 10
    assert result["evidence"]["listings_found"] == 4
    assert result["evidence"]["best_channel"] == "OfferUp"
    assert "asking" in result["note"].lower()
    # Cached for scoring; cache read never fetches.
    cached = service.cached("Wooden Bookshelf")
    assert cached and cached["evidence"]["listings_found"] == 4
    signal = salepoints.evidence_signal(cached)
    assert signal["asking_median"] == result["evidence"]["asking_median"]


def test_search_blocked_live_channel_honest_no_retry():
    calls = []

    def blocked(url):
        calls.append(url)
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    service = salepoints.SalepointService(fetcher=blocked)
    result = service.search("rare thing", buy_in=0)
    by_key = {c["key"]: c for c in result["channels"]}
    assert by_key["offerup"]["status"] == "blocked"
    assert "403" in by_key["offerup"]["note"]
    assert by_key["offerup"]["listings"] == []
    assert len(calls) == 2  # one attempt per live channel, no retry loop
    assert result["evidence"]["listings_found"] == 0


def test_net_keep_unknown_fee_is_blank_not_guessed():
    walmart = next(c for c in salepoints.CHANNELS if c["key"] == "walmart")
    assert salepoints.net_keep(100, walmart, 0) is None
    poshmark = next(c for c in salepoints.CHANNELS if c["key"] == "poshmark")
    assert salepoints.net_keep(10, poshmark, 0) == 7.05  # $2.95 flat under $15


def test_clean_query_drops_demo_labels():
    assert salepoints.clean_query("Wooden bookshelf — curbside pickup (DEMO)") == "Wooden bookshelf"


def test_scoring_salepoint_evidence_moves_chance_only_when_searched():
    item = {"id": "x", "title": "Wooden bookshelf", "category": "Furniture",
            "buy_in": 0, "effective_price": 45, "profit": 40, "gate": "free",
            "comps": []}
    profile = {"typical_sold_price": None}
    base = scoring.probability_of_sale(item, profile, 0, 0)
    strong = scoring.probability_of_sale(
        item, profile, 0, 0,
        salepoint_signal={"listings_found": 8, "asking_median": 52.5,
                          "live_channels": ["OfferUp", "Poshmark"]})
    empty = scoring.probability_of_sale(
        item, profile, 0, 0,
        salepoint_signal={"listings_found": 0, "asking_median": None,
                          "live_channels": []})
    assert strong["probability_pct"] > base["probability_pct"] > empty["probability_pct"]
    assert any("Salepoints:" in line for line in strong["indicators"])
    assert not any("Salepoints:" in line for line in base["indicators"])


def test_api_salepoints_directory_and_status(client):
    status = client.get("/api/salepoints/status").json()
    keys = {c["key"]: c["access"] for c in status["channels"]}
    assert keys["offerup"] == "live" and keys["ebay"] == "needs_key"
    items = client.get("/api/items").json()
    result = client.get(f"/api/items/{items[0]['id']}/salepoints").json()
    assert result["query"]
    assert {c["key"] for c in result["channels"]} >= {"offerup", "poshmark", "ebay"}
    assert client.get("/api/items/nope/salepoints").status_code == 404
    assert client.post("/api/salepoints/search", json={"query": "  "}).status_code == 400
