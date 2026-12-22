"""Item search across available-item sources (Deo 2026-12-21).
Marketplace/Craigslist/Google available items + Deo products.
Source labels + counts dynamic from items on file; honest badges
API / LIVE / OPEN BY HAND / NEEDS KEY. Nothing scraped/faked."""
from __future__ import annotations
import urllib.parse
from collections import Counter

def _source(item):
    s=str(item.get("source") or "").strip()
    if s: return s
    sys=(item.get("meta") or {}).get("source_system")
    return {"stainlessdeoism":"StainlessDeoism.biz","deliverable_find":"Deliverable find"}.get(sys,"No source named")

def _match(item,q):
    if not q: return True
    hay=" ".join(str(item.get(k) or "") for k in ("title","description","category","source","location"))+" "+" ".join(item.get("tags") or [])
    return all(w in hay.lower() for w in q.lower().split())

def item_search(items, query=""):
    q=(query or "").strip(); enc=urllib.parse.quote_plus(q or "items for sale")
    matched=[i for i in items if _match(i,q)]
    counts=Counter(_source(i) for i in matched)
    deo=[i for i in matched if _source(i)=="StainlessDeoism.biz" or (i.get("meta") or {}).get("source_system")=="stainlessdeoism"]
    def local(name): return sum(c for s,c in counts.items() if name.lower() in s.lower())
    sources=[
      {"key":"deo_products","label":"Deo products (StainlessDeoism.biz)","badge":"LIVE","count":len(deo),"url":"https://stainlessdeoism.biz","note":"Your store products, loaded in Step 1."},
      {"key":"facebook_marketplace","label":"Facebook Marketplace available items","badge":"OPEN BY HAND","count":local("facebook"),"url":f"https://www.facebook.com/marketplace/search/?query={enc}","note":"Login-walled, no listing API — open by hand."},
      {"key":"craigslist","label":"Craigslist available items","badge":"OPEN BY HAND","count":local("craigslist"),"url":f"https://newyork.craigslist.org/search/sss?query={enc}","note":"Automated reads blocked — open by hand."},
      {"key":"google_shopping","label":"Google Shopping available items","badge":"OPEN BY HAND","count":local("google"),"url":f"https://www.google.com/search?tbm=shop&q={enc}","note":"Google catch-all, open by hand, never scraped."},
      {"key":"google_search","label":"Google Search available items","badge":"OPEN BY HAND","count":0,"url":f"https://www.google.com/search?q={enc}+for+sale","note":"Catch-all search, open by hand."},
      {"key":"ebay","label":"eBay available items","badge":"NEEDS API KEY","count":local("ebay"),"url":f"https://www.ebay.com/sch/i.html?_nkw={enc}","note":"Live Browse API needs eBay key; open by hand meanwhile."},
      {"key":"offerup","label":"OfferUp available items","badge":"LIVE PRICES","count":local("offerup"),"url":f"https://offerup.com/search?q={enc}","note":"Live asking listings."},
      {"key":"poshmark","label":"Poshmark available items","badge":"LIVE PRICES","count":local("poshmark"),"url":f"https://poshmark.com/search?query={urllib.parse.quote(q or 'items')}","note":"Live asking listings."},
    ]
    return {"query":q,"total_matched":len(matched),
      "source_counts":[{"name":n,"count":c} for n,c in counts.most_common()],
      "sources":sources,
      "items":[{"id":i.get("id"),"title":i.get("title"),"source":_source(i),
        "is_deo_product":_source(i)=="StainlessDeoism.biz",
        "buy_in":i.get("buy_in"),"sale_price":i.get("sale_price"),
        "profit":i.get("profit"),"likely_profit":i.get("likely_profit"),
        "buyer_matches_url":f"/api/items/{i.get('id')}/buyer-matches"} for i in matched],
      "other_items_count":sum(1 for i in matched if _source(i)!="StainlessDeoism.biz"),
      "note":"Other items from Marketplace/Craigslist/Google/free sources are sellable flips too, not only Deo products — each carries profit + buyer match. Counts are dynamic from items on file. Open-by-hand/needs-key sources are labelled honestly — no listing invented."}
