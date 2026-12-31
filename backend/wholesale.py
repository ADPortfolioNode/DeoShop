"""Deo products -> wholesale / franchise buyers (Deo 2026-12-21).

Workflow: his items as products to wholesalers and franchise buyers,
high-probability channels first. Metadata builds the searches; every
resource is honest (OPEN BY HAND / NEEDS ACCOUNT / NEEDS KEY), no
buyer, contact, cost, or probability evidence is invented. Scores are
transparent fit scores from recorded fields only — a ranking aid,
never a promised close rate. Outreach is draft-only, exact-text
approval before any send. Legal lane: own the product / wholesale
agreement as seller of record; never sell-then-buy retail arbitrage.
"""
from __future__ import annotations
import re, urllib.parse
from . import salepoints
from .buyermatch import metadata_terms
from . import printful, pricing

APPAREL = ("shirt", "tee", "hoodie", "sweatshirt", "hat", "cap", "apparel",
           "clothing", "jacket", "dress", "pants", "shoes", "sneaker")
WHOLESALE_WORDS = ("wholesale", "bulk", "franchise", "retailer", "distributor",
                   "stockist", "reseller", "merchant", "boutique", "uniform",
                   "corporate gift", "merch")


def is_deo_product(item):
    meta = item.get("meta") or {}
    return (meta.get("source_system") == "stainlessdeoism"
            or "stainlessdeoism" in str(item.get("source", "")).lower())


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def effective_category(item):
    """Denise flag 2026-12-21: store category 'AI & Productivity Tools'
    on a t-shirt poisoned wholesale queries. Title/tags win when they
    name apparel plainly; recorded category otherwise."""
    hay = " ".join([item.get("title", "")] + list(item.get("tags") or [])).lower()
    for word, label in (("t-shirt", "t-shirts"), ("tshirt", "t-shirts"),
                        ("hoodie", "hoodies"), ("sweatshirt", "sweatshirts"),
                        ("hat", "hats"), ("cap", "caps"), ("shirt", "shirts")):
        if word in hay:
            return label
    return item.get("category") or ""


def product_profile(item):
    m = metadata_terms(item)
    hay = " ".join([item.get("title", ""), item.get("category", "")]
                   + list(item.get("tags") or [])).lower()
    apparel = any(w in hay for w in APPAREL)
    retail = _num(item.get("requested_price")) or _num(item.get("market_max"))
    cost = _num(item.get("buy_in"))
    cost_known = bool(cost and cost > 0)
    # Deo 2026-12-22: Printful is the vendor for store buy-in; paid
    # orders are honored by vendor fulfilment (no stock bought ahead),
    # display price already keystoned. Profit uses item COST, not
    # retail. Customer pays retail unless bulk is in consideration,
    # then wholesale = cost + $5 negotiation room (correction
    # 2026-12-22, supersedes half-margin). Profit = retail - cost.
    # Cost unknown -> wholesale/profit unknown,
    # never a % of retail.
    margin_total = pricing.profit_margin(retail, cost if cost_known else None)
    bulk = pricing.bulk_unit_price(retail, cost if cost_known else None)
    keystone = pricing.keystone_display_price(cost if cost_known else None)
    tiers = []
    for moq in (12, 24, 50, 100):
        unit = bulk
        margin = round(unit - cost, 2) if unit and cost_known else None
        tiers.append({"moq": moq, "unit_price": unit,
                      "order_value": round(unit * moq, 2) if unit else None,
                      "retailer_margin_pct": (round((retail - unit) / retail * 100)
                                              if unit and retail else None),
                      "deo_margin": margin,
                      "deo_margin_pct": (round(margin / unit * 100) if margin is not None and unit else None),
                      "viable": (margin > 0 if margin is not None else None)})
    meta = item.get("meta") or {}
    readiness = [
        ("photos", bool(item.get("photos")), "product photos on file"),
        ("description", bool(item.get("description")), "description / line-sheet copy"),
        ("retail_price", retail is not None, "retail price recorded"),
        ("real_cost", cost_known, "Printful.com price recorded as cost (sync token or record by hand); wholesale = cost + $5 negotiation room"),
        ("category_tags", bool(item.get("category") or item.get("tags")), "category/tags for buyer metadata"),
        ("variants", bool(meta.get("size") or meta.get("color") or len(item.get("photos") or []) > 1),
         "size/color variants evidenced"),
        ("upc_gtin", bool(meta.get("upc") or meta.get("gtin") or meta.get("sku")),
         "UPC/GTIN/SKU recorded (retailers/franchise often require)"),
        ("case_pack_lead", bool(meta.get("case_pack") or meta.get("lead_time")),
         "case pack + lead time recorded"),
    ]
    ready = sum(1 for _, ok, _ in readiness if ok)
    return {"is_deo_product": is_deo_product(item), "apparel": apparel,
            "retail_price": retail, "cost_known": cost_known,
            "unit_cost": cost if cost_known else None,
            "customer_price": retail,
            "bulk_unit_price": bulk,
            "wholesale_unit_price": bulk,
            "negotiation_room": 5.00 if bulk else None,
            "cost_floor": cost if cost_known else None,
            "negotiation": ("negotiate from cost + $5; never break the "
                            "cost floor" if bulk else None),
            "test_wholesale_price": bulk,  # compat alias, now cost-based
            "profit_margin": margin_total,
            "bulk_profit": (round(bulk - cost, 2) if bulk and cost_known else None),
            "wholesale_profit": (round(bulk - cost, 2) if bulk and cost_known else None),
            "keystone_display_price": keystone,
            "display_keystoned": (retail >= keystone if retail and keystone else None),
            "vendor": "Printful",
            "vendor_fulfilment": ("Printful vendor fulfilment: paid orders "
                                  "honored, no stock bought ahead"),
            "pricing_rule": ("Cost is the Printful.com price; "
                             "StainlessDeoism sale price is keystoned; "
                             "wholesale = cost + $5 negotiation room — "
                             "negotiate from there, never break the cost floor; "
                             "profit = retail - cost"),
            "tiers": tiers,
            "printful_cost": printful.cost_breakdown(item),
            "retail_margin": (round(retail - cost, 2) if retail and cost_known else None),
            "readiness": [{"key": k, "ok": ok, "label": label} for k, ok, label in readiness],
            "readiness_pct": round(ready / len(readiness) * 100),
            "metadata": m, "effective_category": effective_category(item)}


def wholesale_queries(item):
    m = metadata_terms(item); q = m["query"]; cat = effective_category(item) or q
    loc = item.get("location") or "Queens NY"
    if "online" in loc.lower() or "stainless" in loc.lower():
        loc = "Queens NY"
    return [
        {"kind": "wholesale_buyer", "query": f"who's looking for wholesale {cat}",
         "why": "wholesale buyers asking for this category"},
        {"kind": "distributor", "query": f"{cat} wholesale distributor buyer {loc}",
         "why": "distributors who stock this category near Deo"},
        {"kind": "stockist", "query": f"independent retailer stockist wholesale {q}",
         "why": "shops that stock products like this"},
        {"kind": "franchise", "query": f"franchise locations bulk merch buyer {cat}",
         "why": "franchise groups buying for many locations"},
        {"kind": "corporate", "query": f"corporate gifts bulk order {cat} buyer",
         "why": "corporate/uniform bulk orders"},
        {"kind": "campus_gift", "query": f"campus bookstore gift shop wholesale {cat}",
         "why": "campus/gift retail buyers"},
        {"kind": "wholesale_outlet", "query": f"wholesale outlet stores cash and carry {cat} buyer Queens NY",
         "why": "wholesale outlets preferred — outlet/cash-and-carry customers for this category"},
        {"kind": "outlet_jobber", "query": f"wholesale jobber outlet distributor {cat} New York buyer",
         "why": "jobbers/outlets who move bulk lots to smaller retailers"},
    ]


def _channel(key, label, base, badge, url, why, apparel_bonus=0):
    return {"key": key, "label": label, "base_fit": base, "badge": badge,
            "url": url, "why": why, "apparel_bonus": apparel_bonus}


def channel_targets(item, profile, buyers):
    """Rank wholesale/franchise channels by transparent fit score.

    Score = channel base fit + category fit + readiness share +
    recorded-buyer evidence - access friction. Every factor is shown;
    unknown evidence scores 0 and says so."""
    m = metadata_terms(item); q = m["query"]; cat = effective_category(item) or q
    enc = urllib.parse.quote_plus(q); cenc = urllib.parse.quote_plus(cat)
    g = lambda s: "https://www.google.com/search?q=" + urllib.parse.quote_plus(s)
    channels = [
        _channel("wholesale_outlets", "Wholesale outlets / cash-and-carry (preferred)", 40,
                 "OPEN BY HAND", g(f"wholesale outlet stores cash and carry {cat} buyer Queens NY"),
                 "Preferred lane (Deo): outlets buy bulk lots for resale; walk-in pitch + sample, deposit gate before fulfilment.", 8),
        _channel("outlet_jobbers", "Wholesale jobbers / outlet distributors", 36,
                 "OPEN BY HAND", g(f"wholesale jobber outlet distributor {cat} New York buyer"),
                 "Jobbers place bulk product into outlet/small-retail channels; needs tier pricing + lead time.", 6),
        _channel("local_retailers", "Local independent retailers / boutiques", 34,
                 "OPEN BY HAND", g(f"independent boutique retailer wholesale {cat} Queens NY"),
                 "Walk-in-able shops; small first orders, fast yes/no.", 8),
        _channel("faire", "Faire wholesale marketplace", 32, "NEEDS ACCOUNT",
                 "https://www.faire.com/brand", "Retailers already buying wholesale there; brand account + approval.", 6),
        _channel("franchise_groups", "Franchise groups / multi-location buyers", 30,
                 "OPEN BY HAND", g(f"franchise group bulk merch buyer {cat}"),
                 "One yes can mean many locations; longer cycle, needs line sheet + UPC.", 4),
        _channel("corporate_uniform", "Corporate gifts / uniform / team bulk buyers", 28,
                 "OPEN BY HAND", g(f"corporate gifts bulk order {cat} buyer"),
                 "Bulk orders without retail shelf space.", 10),
        _channel("rangeme", "RangeMe retail buyers", 26, "NEEDS ACCOUNT",
                 "https://www.rangeme.com/suppliers", "Retail category buyers review products there; supplier account.", 2),
        _channel("distributors", "Wholesale distributors", 24, "OPEN BY HAND",
                 g(f"{cat} wholesale distributor buyer New York"),
                 "Volume lane; needs case pack, lead time, margin proof.", 2),
        _channel("campus_gift", "Campus bookstores / gift shops", 24, "OPEN BY HAND",
                 g(f"campus bookstore gift shop wholesale {cat}"),
                 "Apparel/gift fit, seasonal buying.", 10),
        _channel("linkedin", "LinkedIn buyers (retail/franchise merch)", 20,
                 "NEEDS ACCOUNT", f"https://www.linkedin.com/search/results/all/?keywords={cenc}%20wholesale%20buyer",
                 "Named people search; outreach draft-only, exact approval.", 2),
        _channel("thomasnet", "Thomasnet distributors", 18, "OPEN BY HAND",
                 f"https://www.thomasnet.com/search.html?what={enc}",
                 "Industrial/distributor directory evidence.", 0),
        _channel("trade_shows", "Trade shows / wholesale markets", 16, "OPEN BY HAND",
                 g(f"{cat} wholesale trade show buyer exhibitor"),
                 "Face-to-face buyers; travel/time cost, verify dates.", 4),
    ]
    evidence = 10 if buyers else 0
    readiness_pts = round(profile["readiness_pct"] / 100 * 25)
    friction = {"OPEN BY HAND": 0, "NEEDS ACCOUNT": 6, "NEEDS KEY": 8}
    out = []
    for c in channels:
        cat_pts = c.pop("apparel_bonus") if profile["apparel"] else 2
        factors = [
            {"factor": "channel fit", "points": c["base_fit"]},
            {"factor": "category fit" + (" (apparel)" if profile["apparel"] else ""), "points": cat_pts},
            {"factor": f"wholesale pack readiness {profile['readiness_pct']}%", "points": readiness_pts},
            {"factor": "buyers on file evidence" if buyers else "no wholesale buyer on file yet",
             "points": evidence},
            {"factor": f"access friction ({c['badge'].lower()})", "points": -friction[c["badge"]]},
        ]
        score = max(0, min(100, sum(f["points"] for f in factors)))
        out.append({**c, "probability_pct": score,
                    "band": "HIGH" if score >= 65 else "MEDIUM" if score >= 45 else "LOW",
                    "factors": factors})
    return sorted(out, key=lambda c: -c["probability_pct"])


def wholesale_buyers_on_file(item, profile, buyers):
    hay = " ".join([item.get("title", ""), item.get("category", "")]
                   + list(item.get("tags") or [])).lower()
    out = []
    for b in buyers:
        blob = " ".join([str(b.get("name", "")), str(b.get("source", "")),
                         str(b.get("notes", ""))]
                        + [str(w) for w in (b.get("wants") or [])]).lower()
        wholesale = any(w in blob for w in WHOLESALE_WORDS)
        wants = [str(w).lower() for w in (b.get("wants") or [])]
        hay_words = set(re.findall(r"[a-z0-9]+", hay))
        match = b.get("item_id") == item.get("id") or any(
            w and (w in hay or hay in w
                   or bool(set(re.findall(r"[a-z0-9]+", w)) & hay_words))
            for w in wants)
        if not (wholesale and match):
            continue
        score, factors = 40, [{"factor": "wholesale/franchise buyer on file, wants match", "points": 40}]
        if b.get("contact"):
            score += 15; factors.append({"factor": "contact recorded", "points": 15})
        top, test = _num(b.get("max_price")), profile["test_wholesale_price"]
        if top is not None and test is not None:
            pts = 25 if top >= test else 5
            score += pts
            factors.append({"factor": f"top price ${top:g} vs wholesale price ${test:g} (cost + $5 negotiation room)", "points": pts})
        else:
            factors.append({"factor": "top price unknown — not guessed", "points": 0})
        if b.get("location"):
            score += 10; factors.append({"factor": "location recorded", "points": 10})
        if str(b.get("status", "")).lower() in ("warm", "replied", "deposit", "ordered"):
            score += 10; factors.append({"factor": f"status {b['status']}", "points": 10})
        out.append({**b, "probability_pct": min(100, score), "factors": factors})
    return sorted(out, key=lambda b: -b["probability_pct"])


def google_dial_in(item, profile):
    """Google dial-in queries where wholesale purchasers are listed.

    Relevance is a transparent fit score from query intent + category
    fit + location — NOT a Google result count (Google is open-by-hand,
    never scraped, counts never invented)."""
    m = metadata_terms(item); q = m["query"]; cat = effective_category(item) or q
    loc = "Queens NY"
    specs = [
        ("wholesale outlets", f"wholesale outlet stores cash and carry {cat} buyer {loc}", 42,
         "outlets preferred: listed wholesale purchasers near Deo"),
        ("outlet jobbers", f"wholesale jobber outlet distributor {cat} New York buyer", 38,
         "jobbers who place bulk lots into outlets"),
        ("distributors", f"{cat} wholesale distributor buyer contact New York", 34,
         "distributor purchasers with contact pages"),
        ("retail stockists", f"independent retailer stockist wholesale {q} {loc}", 30,
         "shops listing wholesale/stockist enquiries"),
        ("franchise buyers", f"franchise group bulk merch buyer {cat} contact", 28,
         "franchise/multi-location purchasers"),
        ("corporate bulk", f"corporate gifts bulk order {cat} buyer contact", 24,
         "corporate/uniform bulk purchasers"),
        ("wanted posts", f"\"looking for\" wholesale {cat} buyer", 22,
         "buyers stating a want in their own words"),
    ]
    out = []
    for lane, query, base, why in specs:
        factors = [{"factor": "query intent", "points": base},
                   {"factor": "category fit" + (" (apparel)" if profile["apparel"] else ""),
                    "points": 18 if profile["apparel"] else 6},
                   {"factor": "location dialled (Queens NY)", "points": 12 if loc in query else 4},
                   {"factor": f"pack readiness {profile['readiness_pct']}%",
                    "points": round(profile["readiness_pct"] / 100 * 20)},
                   {"factor": "access friction (open by hand)", "points": -4}]
        score = max(0, min(100, sum(f["points"] for f in factors)))
        out.append({"lane": lane, "query": query, "why": why,
                    "relevance_pct": score, "factors": factors,
                    "badge": "OPEN BY HAND — Google",
                    "url": "https://www.google.com/search?q=" + urllib.parse.quote_plus(query),
                    "result_count": None,
                    "count_note": "Google result count unknown until opened by hand — never scraped or invented"})
    return sorted(out, key=lambda d: -d["relevance_pct"])


def pitch_draft(item, profile):
    price = (f"${profile['bulk_unit_price']:g}" if profile["bulk_unit_price"]
             else "[wholesale price after Printful cost is known]")
    retail = (f"${profile['retail_price']:g}" if profile["retail_price"] else "[retail price]")
    return (
        f"Hi [buyer name] — I make “{item.get('title')}” "
        f"({effective_category(item) or 'retail product'}), retailing at {retail}. "
        f"Wholesale price {price}/unit at 12+ units (cost + $5 negotiation room; same at 24/50/100); "
        f"single customer orders pay retail. Paid orders fulfilled by our vendor. "
        f"Sizes/colors: [confirm variants]. Lead time: [confirm]. "
        f"Happy to send a sample / line sheet. Open to a small first order?\n"
        f"— Anthony Dickerson, StainlessDeoism.biz\n"
        f"[DRAFT ONLY — exact-text approval before sending. Confirm cost, MOQ, "
        f"lead time, UPC and returns first.]")


def wholesale_workflow(item, buyers):
    profile = product_profile(item)
    on_file = wholesale_buyers_on_file(item, profile, buyers)
    channels = channel_targets(item, profile, on_file)
    queries = wholesale_queries(item)
    dial_in = google_dial_in(item, profile)
    steps = [
        {"step": 1, "title": "Wholesale pack", "gate": "photos, description, retail price, real cost, variants, UPC, case pack/lead time recorded",
         "done": profile["readiness_pct"] == 100,
         "detail": f"Pack {profile['readiness_pct']}% ready — unchecked items below are the blockers."},
        {"step": 2, "title": "Price tiers", "gate": "customer pays keystoned retail; wholesale = cost + $5 negotiation room",
         "done": profile["bulk_unit_price"] is not None and profile["cost_known"],
         "detail": "Bulk/profit unknown until Printful cost synced/recorded — never a % of retail." if not profile["cost_known"]
                   else f"Retail ${profile['retail_price']:g}; Printful cost ${profile['unit_cost']:g} (floor — never break it); profit ${profile['profit_margin']:g}; wholesale ${profile['bulk_unit_price']:g}/unit at 12/24/50/100 — negotiate from there."},
        {"step": 3, "title": "High-probability targets", "gate": "channels ranked by shown fit factors; buyers on file first",
         "done": bool(channels), "detail": f"{len(channels)} channels ranked, {len(on_file)} wholesale/franchise buyer(s) on file."},
        {"step": 4, "title": "Pitch draft", "gate": "draft only — exact-text approval before any send",
         "done": True, "detail": "Draft generated from metadata; nothing sent."},
        {"step": 5, "title": "Sample / deposit gate", "gate": "sample or deposit before bulk fulfilment; no spend on hope",
         "done": False, "detail": "Buyer commitment first, then produce/ship."},
        {"step": 6, "title": "Fulfil legal", "gate": "own product / wholesale agreement as seller of record; invoice + ledger",
         "done": False, "detail": "Never sell-then-buy retail arbitrage."},
    ]
    top = channels[0] if channels else None
    inference = (
        f"Wholesale inference for “{item.get('title')}”: "
        f"{'your product' if profile['is_deo_product'] else 'not marked your product'}, "
        f"pack {profile['readiness_pct']}% ready, "
        f"customer pays retail {('$' + format(profile['retail_price'], 'g')) if profile['retail_price'] else 'unknown'}, "
        f"wholesale {('$' + format(profile['bulk_unit_price'], 'g') + '/unit = cost + $5 negotiation room — negotiate from there, never break the cost floor') if profile['bulk_unit_price'] else 'unknown until Printful cost known — not guessed from retail'}, "
        f"paid orders honored by Printful vendor fulfilment, "
        f"Printful cost {('$' + format(profile['unit_cost'], 'g') + ' (Printful.com price)') if profile['cost_known'] else 'UNKNOWN — needs token sync or Printful price by hand, margin not guessed'}. "
        f"Wholesale outlets preferred. Highest-probability channel: {top['label']} ({top['probability_pct']}%, {top['band']}) "
        f"by shown factors. {len(on_file)} wholesale/franchise buyer(s) on file; "
        f"other channels are searches to open — no buyer invented.")
    return {"item_id": item.get("id"), "title": item.get("title"),
            "profile": profile, "queries": queries, "channels": channels,
            "buyers_on_file": on_file, "steps": steps,
            "pitch_draft": pitch_draft(item, profile),
            "google_dial_in": dial_in,
            "counts": {"channels": len(channels), "queries": len(queries),
                       "google_dial_in": len(dial_in),
                       "buyers_on_file": len(on_file),
                       "high_probability": sum(1 for c in channels if c["band"] == "HIGH")},
            "inference": inference,
            "note": "Probability = transparent fit score from recorded fields, not a promised close rate. "
                    "Resources labelled OPEN BY HAND / NEEDS ACCOUNT — no buyer or contact invented. "
                    "Outreach draft-only, exact-text approval. Legal: own it / wholesale agreement, never retail arbitrage."}

# --- Franchise custom-art buyers (Deo 2026-12-31) ---
# Franchises/multi-location groups looking for custom art retail
# products like Deo's (StainlessDeoism art apparel/merch) to stock or
# co-brand across locations. Find -> market -> draft; no outreach sent,
# no buyer/contact invented, searches open by hand.
FRANCHISE_SEGMENTS = [
    ("franchise_gift", "Franchise gift / souvenir shops", 38,
     "franchise gift shop wholesale custom art merch buyer",
     "local-art souvenir line for every location; small test order per store"),
    ("coffee_chains", "Coffee / cafe franchise chains", 34,
     "coffee franchise chain wholesale custom art apparel merch buyer",
     "staff + retail art tees/hoodies matching brand culture"),
    ("gym_franchise", "Gym / fitness franchise", 34,
     "gym franchise wholesale custom art apparel merch buyer",
     "member retail art apparel, location drops"),
    ("barbershop_chains", "Barbershop / salon franchise chains", 32,
     "barbershop franchise chain wholesale custom art merch buyer",
     "culture-fit art apparel retail corner"),
    ("hotel_franchise", "Hotel franchise gift retail", 30,
     "hotel franchise gift shop wholesale custom art products buyer",
     "destination art products guests take home"),
    ("restaurant_franchise", "Restaurant franchise merch retail", 28,
     "restaurant franchise wholesale custom art merch retail buyer",
     "branded-art retail line beyond uniforms"),
    ("franchise_expo", "Franchise expos / associations", 26,
     "franchise expo association merch supplier buyer custom art",
     "meet multi-unit owners in one room; verify dates by hand"),
    ("multi_unit_owners", "Multi-unit franchise owners", 36,
     "multi unit franchise owner wholesale custom art retail products buyer",
     "one owner, many doors — pilot in one location, roll out on sell-through"),
]

def franchise_custom_art(item, buyers):
    profile = product_profile(item)
    cat = effective_category(item) or metadata_terms(item)["query"]
    g = lambda s: "https://www.google.com/search?q=" + urllib.parse.quote_plus(s)
    segments = []
    for key, label, base, query, angle in FRANCHISE_SEGMENTS:
        q = f"{query} {cat}"
        factors = [{"factor": "segment fit for custom art retail", "points": base},
                   {"factor": "category fit" + (" (apparel)" if profile["apparel"] else ""),
                    "points": 16 if profile["apparel"] else 6},
                   {"factor": f"pack readiness {profile['readiness_pct']}%",
                    "points": round(profile["readiness_pct"] / 100 * 25)},
                   {"factor": "your product" if profile["is_deo_product"] else "not marked your product",
                    "points": 10 if profile["is_deo_product"] else 0},
                   {"factor": "access friction (open by hand)", "points": -4}]
        score = max(0, min(100, sum(f["points"] for f in factors)))
        segments.append({"key": key, "label": label, "query": q, "url": g(q),
                         "badge": "OPEN BY HAND", "pitch_angle": angle,
                         "buyer_role": "franchise merch / retail buyer, multi-unit owner",
                         "fit_pct": score,
                         "band": "HIGH" if score >= 65 else "MEDIUM" if score >= 45 else "LOW",
                         "factors": factors})
    segments.sort(key=lambda s: -s["fit_pct"])
    on_file = wholesale_buyers_on_file(item, profile, buyers)
    price = (f"${profile['bulk_unit_price']:g}/unit wholesale (cost + $5 negotiation room)"
             if profile["bulk_unit_price"] else "[wholesale after Printful cost known]")
    draft = (f"Hi [buyer name] — Anthony Dickerson, StainlessDeoism. I make custom art "
             f"retail products like “{item.get('title')}” ({cat}). For your locations: "
             f"{price} at 12+ units, paid orders vendor-fulfilled, pilot in one store, "
             f"roll out on sell-through. Sample + line sheet available. Open to a pilot?\n"
             f"[DRAFT ONLY — exact-text approval before sending. Nothing sent.]")
    steps = [
        {"step": 1, "title": "Find", "detail": f"{len(segments)} franchise segments ranked; open searches by hand, record real buyers only."},
        {"step": 2, "title": "Qualify", "detail": "Locations count, retail corner, current merch, buyer name/role — verify, never invent."},
        {"step": 3, "title": "Market", "detail": "Pitch angle per segment + sample/line sheet; pilot one location first."},
        {"step": 4, "title": "Draft", "detail": "Outreach draft only — exact-text approval before any send."},
        {"step": 5, "title": "Pilot gate", "detail": "Deposit/sample gate before bulk; wholesale agreement, seller of record."},
        {"step": 6, "title": "Roll out", "detail": "Sell-through proof -> more locations; ledger every order."},
    ]
    return {"item_id": item.get("id"), "title": item.get("title"),
            "segments": segments, "steps": steps, "pitch_draft": draft,
            "buyers_on_file": on_file,
            "counts": {"segments": len(segments),
                       "high": sum(1 for s in segments if s["band"] == "HIGH"),
                       "buyers_on_file": len(on_file)},
            "inference": (f"Franchise custom-art buyers for “{item.get('title')}”: "
                          f"{len(segments)} segments ranked, top {segments[0]['label']} "
                          f"({segments[0]['fit_pct']}%). Searches open by hand — no buyer "
                          f"invented, no outreach sent."),
            "note": "Draft-only outreach, exact-text approval. Wholesale = cost + $5, never below cost floor."}
