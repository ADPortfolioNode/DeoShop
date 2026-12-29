"""Deo 2026-12-28: free shipping-container APIs, parent-child spider.

Western Container Sales + Container Corridor MCPs, no key/account.
Fake transport only — tests never hit the live APIs. Delivered vs
depot prices stay separate; delivery is never guessed.
"""
from pathlib import Path

import pytest

from backend import containers

APP = (Path(__file__).parent.parent / "frontend/src/App.jsx").read_text()
CONCIERGE = (Path(__file__).parent.parent
             / "frontend/src/concierge.js").read_text()

TOOLS = {
    "westerncontainersales": [
        {"name": "find_market", "description": "market",
         "inputSchema": {"required": ["zip"]},
         "annotations": {"readOnlyHint": True}},
        {"name": "get_sale_offers", "description": "sale",
         "inputSchema": {"required": ["zip"]},
         "annotations": {"readOnlyHint": True}},
        {"name": "check_delivery", "description": "delivery",
         "inputSchema": {"required": ["zip", "sku"]},
         "annotations": {"readOnlyHint": True}},
        {"name": "get_rental_offers", "description": "rent",
         "inputSchema": {"required": ["zip"]},
         "annotations": {"readOnlyHint": True}},
    ],
    "containersforsale": [
        {"name": "find_containers", "description": "stock",
         "inputSchema": {"required": []},
         "annotations": {"readOnlyHint": True}},
        {"name": "storage_advisor", "description": "advice",
         "inputSchema": {"required": ["storing"]},
         "annotations": {"readOnlyHint": True}},
    ],
}


def fake_transport(endpoint, payload, timeout):
    host = ("westerncontainersales" if "western" in endpoint
            else "containersforsale")
    method = payload["method"]
    if method == "initialize":
        return {"result": {"protocolVersion": "2025-03-26"}}
    if method == "tools/list":
        return {"result": {"tools": TOOLS[host]}}
    name = payload["params"]["name"]
    args = payload["params"]["arguments"]
    if name == "get_sale_offers":
        data = {"ok": True, "zip": args["zip"],
                "delivery_city": "Hollis, NY 11423, USA",
                "market": {"href": "/shipping-containers-for-sale/"
                                   "new-york/long-island?zip=11423"},
                "offerings": [
                    {"sku": "EWR20SCWWT", "size": "8'x20' Standard",
                     "condition": "WWT", "container_price": 1489,
                     "delivered_price": 2144, "available": True},
                    {"sku": "EWR40HCOTC", "size": "8'x40' High Cube",
                     "condition": "One Trip", "container_price": 3329,
                     "delivered_price": 3984, "available": True}]}
    elif name == "get_rental_offers":
        data = {"ok": True, "offers": [],
                "message": "No rental delivery to that ZIP."}
    elif name == "check_delivery":
        data = {"ok": True, "sku": args["sku"],
                "delivered_price": 2144}
    elif name == "find_containers":
        assert args["location"] == "11423"
        data = {"searched_near": "ZIP 11423",
                "stock_updated": "2026-12-23", "matching_units": 75,
                "units": [
                    {"size": "20' standard", "condition": "As-is (used)",
                     "depot": "New York, NY",
                     "price_at_depot_usd": 1895,
                     "availability": "In stock", "qty": 1,
                     "example_photo": "https://containersforsale.us/x.webp",
                     "unit_page": "https://containersforsale.us/units/ny/",
                     "get_delivered_price":
                         "https://containersforsale.us/request/?unit=ny"}]}
    else:  # pragma: no cover
        raise AssertionError(name)
    return {"result": {"structuredContent": data, "isError": False}}


def test_spider_walks_parent_child_live():
    out = containers.spider(transport=fake_transport)
    assert out["parent_count"] == len(out["parents"]) == 2
    assert out["child_count"] == sum(
        p["child_count"] for p in out["parents"])
    western = out["parents"][0]
    assert western["status"] == "ok" and western["free"]
    assert western["key_required"] is False
    names = [c["name"] for c in western["children"]]
    assert "get_sale_offers" in names and "check_delivery" in names
    delivery = [c for c in western["children"]
                if c["name"] == "check_delivery"][0]
    assert delivery["required"] == ["zip", "sku"]
    corridor = out["parents"][1]
    assert "find_containers" in [c["name"] for c in corridor["children"]]


def test_search_normalizes_delivered_vs_depot_never_guessed():
    out = containers.search_containers("11423",
                                       transport=fake_transport)
    assert out["count"] == len(out["offers"]) == 3
    assert out["counts_by_source"] == {"western": 2, "corridor": 1}
    assert out["status"] == {"western": "ok", "corridor": "ok"}
    depot = [o for o in out["offers"] if o["source"] == "corridor"][0]
    assert depot["price_at_depot"] == 1895
    assert depot["delivered_price"] is None
    assert "never guessed" in depot["delivery_note"]
    assert "Cheapest delivered" in out["verdict"]
    assert "$2,144" in out["verdict"]
    assert out["corridor_meta"]["matching_units"] == 75
    assert out["rental_note"]
    joined = " ".join(out["workflow"])
    assert "delivery ZIP" in joined and "Step 3 finds buyers" in joined


def test_search_bad_zip_and_one_parent_down_honest():
    with pytest.raises(ValueError):
        containers.search_containers("Hollis",
                                     transport=fake_transport)

    def western_down(endpoint, payload, timeout):
        if "western" in endpoint:
            raise OSError("boom")
        return fake_transport(endpoint, payload, timeout)

    out = containers.search_containers("11423",
                                       transport=western_down)
    assert out["count"] == 1
    assert out["status"]["western"].startswith("unreachable")
    assert "No delivered price" in out["verdict"]
    assert "never guessed" in out["verdict"]


def test_check_delivery_child_and_endpoints_and_card():
    out = containers.check_delivery("11423", "EWR20SCWWT",
                                    transport=fake_transport)
    assert out["result"]["delivered_price"] == 2144
    with pytest.raises(ValueError):
        containers.check_delivery("11423", "",
                                  transport=fake_transport)
    from fastapi.testclient import TestClient
    from backend.main import app
    client = TestClient(app)
    bad = client.post("/api/containers/search",
                      json={"zip_code": "abc"})
    assert bad.status_code == 400
    assert "ShippingContainers" in APP
    assert "<ShippingContainers />" in APP
    assert "Spider APIs (parent" in APP
    assert "Search containers" in APP
    assert '"containers"' in CONCIERGE
    assert "containers 11423" in CONCIERGE
