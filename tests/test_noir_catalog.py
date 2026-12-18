"""DeoShop noir redesign (Deo 2026-12-18): Sin City black-and-white
shell, color products, game-like cards, sort/filter/categorize by
category/title/description/meta/tags, product detail page."""

import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
APP = (REPO / "frontend/src/App.jsx").read_text()
CSS = (REPO / "frontend/src/app.css").read_text()


def test_item_description_tags_meta_roundtrip(client):
    created = client.post("/api/items", json={
        "title": "Vintage denim jacket",
        "category": "Fashion",
        "description": "Broken-in denim, brass buttons",
        "tags": ["denim", "vintage"],
        "meta": {"size": "M", "era": "1990s"},
        "buy_in": 0, "requested_price": 60,
    }).json()
    assert created["description"] == "Broken-in denim, brass buttons"
    assert created["tags"] == ["denim", "vintage"]
    assert created["meta"] == {"size": "M", "era": "1990s"}
    assert created["created_at"]  # newest sort has a real stamp
    patched = client.put(f"/api/items/{created['id']}",
                         json={"tags": ["denim", "rare"]}).json()
    assert patched["tags"] == ["denim", "rare"]
    assert patched["description"] == "Broken-in denim, brass buttons"


def test_seed_products_carry_catalog_fields(client):
    items = client.get("/api/items").json()
    assert items, "seed products present"
    for item in items:
        assert item["description"], item["title"]
        assert item["tags"], item["title"]
        assert item["meta"], item["title"]
        assert item["created_at"], item["title"]


def test_catalog_logic_in_node():
    script = """
import { applyCatalog, facets, matchesQuery } from %s;
const items = [
  {id:'a', title:'Wooden bookshelf', category:'Furniture', description:'solid wood shelf',
   tags:['wood','free'], meta:{material:'oak'}, buy_in:0, sale_price:45, profit:40,
   likely_profit:30, probability_pct:75, created_at:'2026-12-10'},
  {id:'b', title:'Pro lens', category:'Cameras', description:'like new glass',
   tags:['lens','pro'], meta:{mount:'E'}, buy_in:90, sale_price:1100, profit:900,
   likely_profit:500, probability_pct:55, created_at:'2026-12-14'},
  {id:'c', title:'Game console', category:'Electronics', description:'retro bundle',
   tags:['retro','games'], meta:{games:6}, buy_in:40, sale_price:120, profit:68,
   likely_profit:60, probability_pct:88, created_at:'2026-12-12'},
];
const ids = (list) => list.map(i => i.id).join(',');
const checks = {
  likely: ids(applyCatalog(items, {sort:'likely'})) === 'b,c,a',
  chance: ids(applyCatalog(items, {sort:'chance'})) === 'c,a,b',
  priceLow: ids(applyCatalog(items, {sort:'price-low'})) === 'a,c,b',
  newest: ids(applyCatalog(items, {sort:'newest'})) === 'b,c,a',
  title: ids(applyCatalog(items, {sort:'title'})) === 'c,b,a',
  byCategory: ids(applyCatalog(items, {category:'Cameras'})) === 'b',
  byTag: ids(applyCatalog(items, {tag:'free'})) === 'a',
  freeOnly: ids(applyCatalog(items, {freeOnly:true})) === 'a',
  searchDesc: matchesQuery(items[0], 'solid shelf'),
  searchMeta: matchesQuery(items[0], 'oak'),
  searchTag: matchesQuery(items[2], 'retro'),
  searchMiss: !matchesQuery(items[0], 'lens'),
  facets: facets(items).categories.length === 3 &&
          facets(items).tags.find(t => t.name === 'free').count === 1,
};
const bad = Object.entries(checks).filter(([,v]) => !v).map(([k]) => k);
if (bad.length) { console.error('FAIL', bad.join(',')); process.exit(1); }
console.log('catalog ok');
""" % json.dumps(str(REPO / "frontend/src/catalog.js"))
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert "catalog ok" in out.stdout


def test_noir_stylesheet_contract():
    # Sin City: black-and-white shell, red sparingly, color product stage.
    assert "--ink: #000" in CSS and "--paper: #fff" in CSS
    assert "--blood:" in CSS
    assert ".card-stage" in CSS and ".detail-hero" in CSS
    # Game-like: dealt-in cards, edge glow, animated meters, fadeouts.
    assert "@keyframes deal-in" in CSS
    assert "@keyframes meter-fill" in CSS
    assert "box-shadow" in CSS and ".card:hover" in CSS
    # No confetti, motion respected.
    assert "confetti" not in CSS.lower().replace("not internet confetti", "")
    assert "prefers-reduced-motion" in CSS


def test_detail_page_and_catalog_ui_wired():
    assert "ProductStage" in APP and "hero" in APP
    assert "CatalogBar" in APP and "applyCatalog" in APP
    assert "Search products" in APP and "Sort by" in APP
    assert "Typical buyer for this" in APP  # mechanism kept on detail
    assert "Google Trends" in APP          # honesty note kept
