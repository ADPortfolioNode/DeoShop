"""Deo 2026-12-21: selected items did not add to flip cart (screen),
items visible from each source + filter across all sources, and
concierge/voice can use all app functions. Zero regression = data
handoffs verified end-to-end, not just endpoints answering."""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
APP = (REPO / "frontend/src/App.jsx").read_text()


def test_cart_handoff_refreshes_and_verifies():
    # The bug: FlipCart pinned to refreshKey={0} never reloaded.
    assert "<FlipCart onOpen={onOpen} refreshKey={0}" not in APP
    assert "refreshKey={cartKey}" in APP
    # Claim only after reading the cart back.
    assert 'const cart = await api("/api/flip-cart")' in APP
    assert "verified in cart" in APP
    assert "nothing claimed added" in APP


def test_source_visible_and_filterable_everywhere():
    assert '" · Source: " + sourceOf(it)' in APP          # Step 2 rows
    assert "Source: {sourceOf(item)}" in APP        # product cards
    assert "All sources" in APP and "Filter source " in APP
    assert APP.count("<CatalogBar") >= 3            # Step1, Step2, shop...


def test_concierge_voice_same_handlers():
    for s in ["Ask concierge", "Voice command", "SpeechRecognition",
              "parseCommand", "runCommand"]:
        assert s in APP, s


def test_catalog_source_filter_and_concierge_parser_in_node():
    script = """
import { applyCatalog, facets, sourceOf } from %s;
import { parseCommand } from %s;
const items = [
  {id:'a', title:'Wooden bookshelf', source:'Poshmark', buy_in:10, likely_profit:5},
  {id:'b', title:'Pro lens', source:'eBay', buy_in:90, likely_profit:50},
  {id:'c', title:'Tee', source:'StainlessDeoism.biz', meta:{source_system:'stainlessdeoism'}, buy_in:0, likely_profit:9},
  {id:'d', title:'Mystery', buy_in:0, likely_profit:1},
];
const ids = (l) => l.map(i=>i.id).join(',');
const f = facets(items);
const checks = {
  sources: f.sources.length === 4,
  posh: ids(applyCatalog(items,{source:'Poshmark'})) === 'a',
  ebay: ids(applyCatalog(items,{source:'eBay'})) === 'b',
  store: ids(applyCatalog(items,{source:'StainlessDeoism.biz'})) === 'c',
  all: applyCatalog(items,{}).length === 4,
  unnamed: sourceOf(items[3]) === 'No source named',
  cmdStep: parseCommand('go to step 2', items, []).step === 2,
  cmdAdd: parseCommand('add selected to flip cart', items, []).action === 'add-selected',
  cmdBuyers: parseCommand('find buyers', items, []).action === 'find-buyers',
  cmdSource: parseCommand('filter source poshmark', items, ['Poshmark','eBay']).source === 'Poshmark',
  cmdAllSrc: parseCommand('all sources', items, []).source === '',
  cmdSelect: parseCommand('select wooden bookshelf', items, []).ids.join(',') === 'a',
  cmdSearch: parseCommand('search lens', items, []).query === 'lens',
  cmdPrepare: parseCommand('prepare flip', items, []).action === 'prepare',
  cmdUnknown: parseCommand('blah blah', items, []).action === 'unknown',
};
console.log(JSON.stringify(checks));
""" % (json.dumps(str(REPO / "frontend/src/catalog.js")),
       json.dumps(str(REPO / "frontend/src/concierge.js")))
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    checks = json.loads(out.stdout.strip().splitlines()[-1])
    assert all(checks.values()), checks


def test_selected_to_cart_backend_handoff(client):
    items = client.get("/api/items").json()
    assert items
    for it in items[:2]:
        client.post("/api/flip-cart/add", json={"item_id": it["id"]})
    cart = client.get("/api/flip-cart").json()
    in_cart = {r["item"]["id"] for r in cart["rows"]}
    assert {items[0]["id"], items[1]["id"]} <= in_cart
