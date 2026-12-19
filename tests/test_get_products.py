"""Deo 2026-12-19: no search/product loader/products visible, only form.
Pin: loader+search first in Step 1, products right below, empty state
plain, autoload refresh race fixed, Add form secondary/search-first."""
from pathlib import Path
APP = (Path(__file__).parent.parent / "frontend/src/App.jsx").read_text()

def test_get_products_loader_first_in_step1():
    step1 = APP.split('aria-label="Step 1 find items"')[1].split('aria-label="Step 2')[0]
    assert step1.index("ProductLoader") < step1.index("Your products")
    assert step1.index("Your products") < step1.index("SourceMenu")
    assert "Get products — search, or load your store" in APP
    assert "Search & add products" in APP
    assert "Load my store products" in APP
    assert "/api/deliverable/find" in APP
    assert "/api/stainless/autoload" in APP

def test_empty_state_plain_never_blank():
    assert "No products yet — your store is loading above" in APP
    assert "No form needed" in APP
    assert "Loading your shop and your store products" in APP
    assert "Your shop could not load" in APP

def test_autoload_refresh_race_fixed():
    # cached autoload (fetched=false) must still refresh parent catalog
    assert "res.products_in_catalog > 0 || res.fetched" in APP

def test_add_form_secondary_search_first():
    assert "Add a product by hand" in APP
    assert "Most products should come from search, not this form" in APP
    assert "Search &amp; load products instead" in APP
