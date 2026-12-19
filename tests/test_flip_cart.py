"""Flip cart + full flip workflow (Deo 2026-12-19).

Rate displayed, cart totals, buyer matching (bulk purchasers,
merchants, channels, buyers on file), automated vs confirm,
drafts prepared never sent.
"""

from pathlib import Path

from backend import flipcart, store


def scored_item(**kw):
    base = {"id": "x1", "title": "Wooden bookshelf", "buy_in": 20,
            "sale_price": 55, "profit": 29.5, "likely_profit": 20,
            "probability_pct": 68, "location": "Queens, NY",
            "description": "Solid wood shelf.", "photos": []}
    return {**base, **kw}


def test_flip_rate_displayed():
    rate = flipcart.flip_rate(scored_item())
    assert rate["rate_pct"] == 100.0
    assert "100% likely return" in rate["plain"]
    assert "68% chance" in rate["plain"]
    free = flipcart.flip_rate(scored_item(buy_in=0))
    assert free["rate_pct"] is None and "FREE" in free["rate_label"]


def test_cart_add_totals_rate_and_steps():
    item = store.add_item({"title": "Wooden bookshelf", "buy_in": 20,
                           "requested_price": 55, "market_max": 55})
    flipcart.add_to_cart(item["id"])
    flipcart.add_to_cart(item["id"])  # never duplicates
    view = flipcart.cart_view([scored_item(id=item["id"])], [])
    assert view["totals"]["items"] == 1
    assert view["totals"]["money_in"] == 20
    assert view["totals"]["likely_keep"] == 20
    assert view["totals"]["cart_rate_pct"] == 100.0
    assert [s["label"] for s in view["steps"]] == [
        "Find the item", "Rate the flip", "Add to flip cart",
        "Find people looking to purchase", "Confirm or automate",
        "List it / make the offer", "Sale", "Keep goes in the ledger"]
    flipcart.remove_from_cart(item["id"])
    assert flipcart.cart_view([], [])["totals"]["items"] == 0


def test_buyer_matching_bulk_merchants_channels():
    buyers = [
        {"name": "Bulk Barn Co", "wants": ["bookshelf"], "max_price": 80,
         "location": "Queens", "item_id": "other"},
        {"name": "Random", "wants": ["bicycle"], "max_price": 500,
         "item_id": "other"},
        {"name": "Direct Buyer", "wants": [], "max_price": 60,
         "item_id": "x1"},
    ]
    matched = flipcart.matched_buyers(scored_item(), buyers)
    assert [b["name"] for b in matched] == ["Bulk Barn Co", "Direct Buyer"]
    channels = flipcart.buyer_channels(scored_item())
    labels = [c["label"] for c in channels]
    assert "Retail bulk purchasers" in labels
    assert "Merchants looking for products" in labels
    assert "Craigslist wanted ads" in labels
    assert all(c["url"].startswith("https://") for c in channels)
    assert all(c["badge"] for c in channels)


def test_prepare_drafts_never_sent_modes():
    item = store.add_item({"title": "Wooden bookshelf", "buy_in": 20,
                           "requested_price": 55, "market_max": 55})
    flipcart.add_to_cart(item["id"])
    flipcart.set_mode("automated")
    state = flipcart.prepare([scored_item(id=item["id"])],
                             {"name": "Anthony Dickerson",
                              "contact": "deoism@gmail.com"})
    draft = state["prepared"][item["id"]]
    assert "not sent" in draft["status"]
    assert "Anthony Dickerson" in draft["body"]
    assert "bulk purchasers" in draft["body"]
    view = flipcart.cart_view([scored_item(id=item["id"])], [])
    assert view["mode"] == "automated"
    steps = {s["key"]: s["status"] for s in view["steps"]}
    assert steps["confirm"] == "done" and steps["offer"] == "done"
    assert steps["sale"] == "waiting"  # never faked
    flipcart.set_mode("confirm")
    view = flipcart.cart_view([scored_item(id=item["id"])], [])
    assert {s["key"]: s["status"] for s in view["steps"]}["confirm"] == "waiting"
    flipcart.confirm_step("confirm")
    view = flipcart.cart_view([scored_item(id=item["id"])], [])
    assert {s["key"]: s["status"] for s in view["steps"]}["confirm"] == "done"


def test_flip_cart_endpoints(client):
    items = client.get("/api/items").json()
    item_id = items[0]["id"]
    view = client.post("/api/flip-cart/add",
                       json={"item_id": item_id}).json()
    assert view["totals"]["items"] == 1
    assert view["rows"][0]["rate"]["plain"].startswith("Flip rate:")
    assert view["rows"][0]["buyer_channels"]
    view = client.post("/api/flip-cart/mode",
                       json={"mode": "automated"}).json()
    assert view["mode"] == "automated"
    assert client.post("/api/flip-cart/mode",
                       json={"mode": "yolo"}).status_code == 400
    view = client.post("/api/flip-cart/prepare").json()
    assert view["rows"][0]["prepared"]["status"].startswith("prepared")
    view = client.delete(f"/api/flip-cart/{item_id}").json()
    assert view["totals"]["items"] == 0
    assert client.post("/api/flip-cart/add",
                       json={"item_id": "nope"}).status_code == 404


def test_flip_cart_ui_controls_plain():
    app = Path("frontend/src/App.jsx").read_text()
    assert "Flip cart — full flip workflow" in app
    assert "Add to flip cart" in app
    assert "Automated flip" in app
    assert "People looking to purchase" in app
    assert "Prepared outreach draft — not sent" in app
    assert "flip rate" in app
