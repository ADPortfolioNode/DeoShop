"""Deo 2026-12-21: match items to buyers — whole point. Item clicked
searches buyers from metadata across all buyer resources."""
import subprocess
from pathlib import Path
from backend import buyermatch

REPO=Path(__file__).resolve().parent.parent
APP=(REPO/"frontend/src/App.jsx").read_text()
TEE={"id":"t1","title":"StainlessDeoism t-shirt","category":"tshirts","tags":["tee","shirt"],"location":"Queens, NY","meta":{"size":"L"}}
BUYERS=[{"id":"b1","name":"Bulk Buyer","wants":["tshirts"],"max_price":12},
        {"id":"b2","name":"Other","wants":["bookshelf"],"max_price":50}]

def test_metadata_queries_whos_looking_wholesale_marketplace():
    qs=[q["query"] for q in buyermatch.buyer_queries(TEE)]
    assert any("who's looking for" in q and "t-shirt" in q for q in qs)
    assert any("wholesale tshirts" in q for q in qs)
    assert any("marketplace buyer searching for" in q for q in qs)

def test_all_buyer_resources_honest_badges():
    r=buyermatch.buyer_resources(TEE)
    keys={x["key"] for x in r}
    assert {"google_looking","google_wholesale","craigslist_wanted","facebook_marketplace","ebay_sold","offerup","poshmark","mercari","nextdoor"} <= keys
    assert all(x["badge"] in {"OPEN BY HAND","NEEDS API KEY","LIVE PRICES"} for x in r)
    assert all(x["url"].startswith("https://") for x in r)

def test_matched_buyers_and_inference():
    out=buyermatch.buyer_matches(TEE,BUYERS)
    assert [b["name"] for b in out["matched_buyers"]]==["Bulk Buyer"]
    assert out["counts"]["resources"]>=9 and "no buyer invented" in out["inference"]

def test_item_click_handoff_rendered():
    assert "/buyer-matches" in APP and "Buyers matched to this item" in APP
    assert "find buyers</button>" in APP  # Step 2 row click opens item
    assert "buyerMatches.inference" in APP

def test_concierge_buyer_match_parser_node():
    script=f"""
import {{ parseCommand }} from {(REPO/'frontend/src/concierge.js').as_uri()!r};
const items=[{{id:'t1',title:'Stainless tee',category:'tshirts',tags:['tee']}}];
const a=parseCommand("who's looking for tshirts",items,[]);
const b=parseCommand('find buyers for tee',items,[]);
const c=parseCommand('hi',items,[]);
console.log(JSON.stringify({{a:a.action,id:a.id,b:b.action,c:c.action}}));
"""
    out=subprocess.run(["node","--input-type=module","-e",script],capture_output=True,text=True)
    assert out.returncode==0, out.stderr
    assert '"a":"buyer-match"' in out.stdout and '"c":"chat"' in out.stdout

def test_item_search_all_sources_dynamic_counts():
    from backend import itemsearch
    items=[{"id":"1","title":"Tee shirt","source":"StainlessDeoism.biz","meta":{"source_system":"stainlessdeoism"}},
           {"id":"2","title":"Tee","source":"Facebook Marketplace"},
           {"id":"3","title":"Bookshelf","source":"Craigslist free section"}]
    out=itemsearch.item_search(items,"tee")
    labels={s["label"]:s for s in out["sources"]}
    assert out["total_matched"]==2
    assert labels["Deo products (StainlessDeoism.biz)"]["count"]==1
    assert labels["Facebook Marketplace available items"]["badge"]=="OPEN BY HAND"
    assert labels["Craigslist available items"]["count"]==0
    assert any("Google" in k for k in labels)
    assert "Search available items" in APP and "ItemSourceSearch" in APP

def test_other_items_profit_buyer_match_each():
    from backend import itemsearch
    items=[{"id":"9","title":"Free tee","source":"Craigslist free section","buy_in":0,"profit":20,"likely_profit":12}]
    out=itemsearch.item_search(items,"tee")
    assert out["other_items_count"]==1
    assert out["items"][0]["profit"]==20 and out["items"][0]["buyer_matches_url"].endswith("/buyer-matches")
    assert "Other items you can sell" in APP and "Match buyers" in APP
