"""Free retail APIs + StainlessDeoism autoload (Deo 2026-12-18).

WooCommerce Store API verified live keyless on stainlessdeoism.biz
(53 products). Fixture tests: mapping, upsert without duplicates,
refresh preserves Deo's fields, cache, unreachable honest status,
sample/needs-key APIs labelled, never loaded as stock.
"""

from backend import retail_apis, store


def woo(pid=1571, name="Radiate tee", price="1919", high="2319"):
    return {
        "id": pid, "name": name, "type": "variable",
        "permalink": f"https://stainlessdeoism.biz/deoism/product/{pid}/",
        "short_description": "<p>Soft &amp; comfy</p>",
        "description": "<p>Long text</p>",
        "prices": {"price": price, "regular_price": price,
                   "price_range": {"min_amount": price, "max_amount": high},
                   "currency_code": "USD", "currency_minor_unit": 2},
        "images": [{"src": "https://stainlessdeoism.biz/img/tee.jpg"}],
        "categories": [{"name": "Art &amp; Design"}],
        "tags": [{"name": "funk"}],
        "is_in_stock": True,
    }


def fetcher_factory(products, calls=None):
    def fetch(url):
        if calls is not None:
            calls.append(url)
        assert "/wp-json/wc/store/v1/products" in url
        return products
    return fetch


def test_map_woo_product_prices_photos_source():
    item = retail_apis.map_woo_product(woo())
    assert item["id"] == "sd-1571"
    assert item["requested_price"] == 19.19
    assert item["market_max"] == 23.19
    assert item["photos"] == ["https://stainlessdeoism.biz/img/tee.jpg"]
    assert item["source"] == "StainlessDeoism.biz"
    assert item["category"] == "Art & Design"
    assert item["description"] == "Soft & comfy"
    assert item["meta"]["source_system"] == "stainlessdeoism"
    assert item["meta"]["cost_known"] is False
    assert "stainlessdeoism" in item["tags"]


def test_autoload_adds_then_refresh_never_duplicates():
    products = [woo(1, "Tee"), woo(2, "Hoodie", "3750", "4850")]
    first = retail_apis.autoload(force=True,
                                 fetcher=fetcher_factory(products))
    assert first["counts"]["added"] == 2
    assert first["products_in_catalog"] == 2
    second = retail_apis.autoload(force=True,
                                  fetcher=fetcher_factory(products))
    assert second["counts"]["added"] == 0
    assert second["counts"]["unchanged"] == 2
    ids = [i["id"] for i in store.list_items() if i["id"].startswith("sd-")]
    assert sorted(ids) == ["sd-1", "sd-2"]


def test_refresh_updates_store_fields_preserves_deos_fields():
    retail_apis.autoload(force=True, fetcher=fetcher_factory([woo(1, "Tee")]))
    store.update_item("sd-1", {"buy_in": 8.50, "negotiated_price": 17.0,
                               "notes": "my note"})
    changed = [woo(1, "Tee V2", "2100", "2500")]
    result = retail_apis.autoload(force=True, fetcher=fetcher_factory(changed))
    assert result["counts"]["updated"] == 1
    item = store.get_item("sd-1")
    assert item["title"] == "Tee V2"
    assert item["requested_price"] == 21.00
    assert item["buy_in"] == 8.50
    assert item["negotiated_price"] == 17.0
    assert item["notes"] == "my note"


def test_product_leaving_store_flagged_not_deleted():
    retail_apis.autoload(force=True,
                         fetcher=fetcher_factory([woo(1), woo(2)]))
    result = retail_apis.autoload(force=True, fetcher=fetcher_factory([woo(1)]))
    assert result["counts"]["not_in_store"] == 1
    gone = store.get_item("sd-2")
    assert gone is not None
    assert gone["meta"]["store_status"] == "not_in_store"


def test_autoload_cached_without_force():
    calls = []
    retail_apis.autoload(force=True,
                         fetcher=fetcher_factory([woo(1)], calls))
    again = retail_apis.autoload(force=False,
                                 fetcher=fetcher_factory([woo(1)], calls))
    assert again["fetched"] is False
    assert len(calls) == 1


def test_unreachable_store_honest_catalog_untouched():
    before = store.list_items()

    def boom(url):
        raise OSError("connection refused")

    result = retail_apis.autoload(force=True, fetcher=boom)
    assert result["last_status"] == "unreachable"
    assert "could not be reached" in result["plain"]
    assert store.list_items() == before


def test_autoload_off_in_config():
    cfg = store.get_config()
    cfg["stainless"]["autoload"] = False
    store.save_config(cfg)
    result = retail_apis.autoload(force=False,
                                  fetcher=fetcher_factory([woo(1)]))
    assert result["fetched"] is False
    assert "off in Config" in result["plain"]


def test_free_apis_directory_honest_labels():
    apis = {a["key"]: a for a in retail_apis.free_apis()}
    assert apis["woocommerce_store"]["access"] == "live"
    assert apis["dummyjson"]["access"] == "sample"
    assert apis["fakestoreapi"]["access"] == "sample"
    assert apis["upcitemdb"]["access"] == "needs_key"
    assert apis["open_food_facts"]["access"] == "blocked"


def test_endpoints_status_and_directory(client):
    status = client.get("/api/stainless/status").json()
    assert status["store_url"] == "https://stainlessdeoism.biz"
    assert status["autoload"] is True
    directory = client.get("/api/retail-apis").json()
    assert directory["free_apis"][0]["key"] == "woocommerce_store"
    assert "stainless" in directory
