"""Item -> buyers matching (Deo 2026-12-21).

Whole point: select list shows items; item clicked searches for
buyers using item metadata — who's looking for tshirts, who's
looking for wholesale tshirts, which marketplace buyer is searching
for tshirts — across all resources that provide buyers. Honest
badges: API / LIVE / OPEN BY HAND / NEEDS KEY. No buyer invented.
"""
from __future__ import annotations
import re, urllib.parse
from . import salepoints
from .flipcart import matched_buyers

STOP = {"the","and","for","with","demo","curbside","pickup","free","new","used"}

def metadata_terms(item):
    raw = [item.get("title",""), item.get("category","")] + list(item.get("tags") or [])
    meta = item.get("meta") or {}
    raw += [str(meta[k]) for k in ("brand","size","material","color","type") if meta.get(k)]
    clean = salepoints.clean_query(item.get("title","")) or item.get("title","")
    words = [w for w in re.findall(r"[a-z0-9]+", " ".join(raw).lower()) if len(w)>2 and w not in STOP]
    return {"query": clean, "category": item.get("category") or "",
            "tags": item.get("tags") or [], "keywords": list(dict.fromkeys(words))[:8],
            "location": item.get("location") or ""}

def buyer_queries(item):
    m = metadata_terms(item); q = m["query"]; cat = m["category"] or q
    return [
        {"kind":"looking","query":f"who's looking for {q}","why":"people asking to buy this item"},
        {"kind":"wholesale","query":f"who's looking for wholesale {cat}","why":"wholesale/bulk buyers for the category"},
        {"kind":"marketplace","query":f"marketplace buyer searching for {q}","why":"marketplace demand for this item"},
        {"kind":"wanted","query":f"{q} wanted to buy","why":"wanted ads naming this item"},
        {"kind":"bulk","query":f"{cat} bulk buyer wholesale purchaser","why":"retail bulk purchasers / merchants"},
    ]

def buyer_resources(item):
    m = metadata_terms(item); q=m["query"]; enc=urllib.parse.quote_plus(q)
    cat=urllib.parse.quote_plus(m["category"] or q)
    loc=urllib.parse.quote_plus(m["location"])
    rows=[
      ("google_looking","Google — who's looking","OPEN BY HAND",f"https://www.google.com/search?q={urllib.parse.quote_plus(buyer_queries(item)[0]['query'])}","Catch-all search, open by hand, never scraped."),
      ("google_wholesale","Google — wholesale buyers","OPEN BY HAND",f"https://www.google.com/search?q=who%27s+looking+for+wholesale+{cat}","Wholesale/bulk buyer search from category metadata."),
      ("craigslist_wanted","Craigslist wanted ads","OPEN BY HAND",f"https://newyork.craigslist.org/search/waa?query={enc}","People posting wanted ads; automated reads blocked."),
      ("facebook_marketplace","Facebook Marketplace buyers","OPEN BY HAND",f"https://www.facebook.com/marketplace/search/?query={enc}","Login-walled; list or answer buyers there."),
      ("ebay_sold","eBay buyers (sold evidence)","NEEDS API KEY",f"https://www.ebay.com/sch/i.html?_nkw={enc}&LH_Sold=1&LH_Complete=1","Sold = real demand; live sold API needs key."),
      ("offerup","OfferUp buyers","LIVE PRICES",f"https://offerup.com/search?q={enc}","Live asking listings prove buyers shop here."),
      ("poshmark","Poshmark buyers","LIVE PRICES",f"https://poshmark.com/search?query={urllib.parse.quote(q)}","Live asking listings prove buyers shop here."),
      ("mercari","Mercari buyers","OPEN BY HAND",f"https://www.mercari.com/search/?keyword={enc}","Marketplace demand, open by hand."),
      ("nextdoor","Nextdoor neighbors buying","OPEN BY HAND",f"https://nextdoor.com/search/?query={enc}","Local neighbor demand, login-walled."),
      ("google_local","Google local merchants buying","OPEN BY HAND",f"https://www.google.com/search?q={cat}+merchant+buying+{loc}","Local merchants stocking this category."),
    ]
    return [{"key":k,"label":l,"badge":b,"url":u,"note":n,"query":q} for k,l,b,u,n in rows]

def buyer_matches(item, buyers):
    m=metadata_terms(item)
    hay=" ".join([item.get("title",""),item.get("category","")]+list(item.get("tags") or [])).lower()
    matched=[]
    for b in buyers:
        wants=[str(w).lower() for w in (b.get("wants") or [])]
        if b.get("item_id")==item.get("id") or any(w and (w in hay or hay in w) for w in wants):
            matched.append({**b,"matched_on":"this item" if b.get("item_id")==item.get("id") else "wants match"})
    matched=sorted(matched,key=lambda b:-(b.get("max_price") or 0))
    resources=buyer_resources(item); queries=buyer_queries(item)
    inference=(f"For “{item.get('title')}” I searched buyer intent from its metadata "
      f"(category {m['category'] or 'unnamed'}, keywords {', '.join(m['keywords']) or 'none'}): "
      f"{len(matched)} buyer(s) on file match, {len(resources)} buyer resources ready, "
      f"{len(queries)} buyer queries built. Open-by-hand channels are labelled — no buyer invented.")
    return {"item_id":item.get("id"),"title":item.get("title"),"metadata":m,
            "queries":queries,"resources":resources,"matched_buyers":matched,
            "counts":{"matched_buyers":len(matched),"resources":len(resources),"queries":len(queries)},
            "inference":inference,
            "note":"Buyers on file are real recorded people. Other resources are searches to open — demand evidence, never invented buyers. Outreach drafts need exact-text approval."}
