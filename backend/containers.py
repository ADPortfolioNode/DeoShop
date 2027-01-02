"""Shipping containers — free MCP APIs, parent-child spider.

Deo 2026-12-28: integrate the free shipping-container APIs and add
containers + workflow; spider the APIs using parent-child.

Parents (free, no key, no account — verified live 2026-12-28):
  western  Western Container Sales MCP
           https://www.westerncontainersales.com/api/mcp
           children: find_market, get_sale_offers, check_delivery,
                     get_rental_offers (discovered by spider)
  corridor Container Corridor MCP
           https://containersforsale.us/mcp
           children: find_containers, storage_advisor, ... (spider)

The spider walks parent -> children with MCP tools/list, so the
child list is what each API actually offers today, never hardcoded
counts. Search calls the buying children and normalizes offers.
Prices are the APIs' own; delivery/resale/keep are never guessed —
a depot price with unknown delivery stays unknown.
"""

from __future__ import annotations

import http.client
import json
import re
import urllib.request

PARENTS = [
    {
        "key": "western",
        "label": "Western Container Sales",
        "endpoint": "https://www.westerncontainersales.com/api/mcp",
        "site": "https://www.westerncontainersales.com",
        "free": True,
        "key_required": False,
    },
    {
        "key": "corridor",
        "label": "Container Corridor",
        "endpoint": "https://containersforsale.us/mcp",
        "site": "https://containersforsale.us",
        "free": True,
        "key_required": False,
    },
]

WORKFLOW = [
    "Enter the delivery ZIP — both free APIs price to that ZIP, "
    "no key and no account.",
    "Compare delivered price (Western) against depot price "
    "(Container Corridor): depot delivery is quoted by hand, "
    "never guessed here.",
    "Check the box by hand before money moves: condition grade, "
    "doors/seals, floor, CSC plate if it will ship, and site "
    "access for the delivery truck.",
    "Bring the chosen container into Step 1 as an item so likely "
    "keep is scored, then Step 3 finds buyers/storage users "
    "before you buy.",
]


def _parse_rpc(text: str) -> dict:
    """JSON-RPC body, plain JSON or SSE data: lines."""
    text = (text or "").strip()
    if not text:
        raise ValueError("empty reply from API")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
        raise ValueError("unreadable reply from API")


def _http_transport(endpoint: str, payload: dict, timeout: float) -> dict:
    body = json.dumps(payload).encode()
    # Read-only idempotent calls: retry, both free APIs drop
    # connections now and then (verified live 2026-12-28).
    last_exc: Exception | None = None
    for _attempt in range(3):
        req = urllib.request.Request(
            endpoint, data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "Accept-Encoding": "identity",
                "User-Agent": "DeoShop/1.0 (container search)",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                try:
                    raw = resp.read()
                except http.client.IncompleteRead as exc:
                    # Container Corridor sometimes closes mid-chunk;
                    # the partial body carries the whole reply.
                    raw = exc.partial or b""
            return _parse_rpc(raw.decode("utf-8", "replace"))
        except Exception as exc:
            last_exc = exc
    raise last_exc  # type: ignore[misc]


def mcp_call(parent: dict, method: str, params: dict | None = None,
             transport=None, timeout: float = 25.0) -> dict:
    """One JSON-RPC call to a parent; returns the result object."""
    send = transport or _http_transport
    reply = send(parent["endpoint"],
                 {"jsonrpc": "2.0", "id": 1, "method": method,
                  "params": params or {}}, timeout)
    if reply.get("error"):
        raise ValueError(str(reply["error"])[:300])
    return reply.get("result") or {}


def tool_call(parent: dict, name: str, arguments: dict,
              transport=None, timeout: float = 25.0) -> dict:
    """tools/call child; structuredContent, else parsed text JSON."""
    result = mcp_call(parent, "tools/call",
                      {"name": name, "arguments": arguments},
                      transport=transport, timeout=timeout)
    if result.get("isError"):
        raise ValueError(f"{name} returned an error")
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured
    for block in result.get("content") or []:
        if block.get("type") == "text":
            try:
                parsed = json.loads(block.get("text") or "")
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed
    return {}


def _declared_link(tool: dict) -> tuple[str, bool]:
    """(url, is_mcp_endpoint) a tool itself declares, else ("", False).

    Only links the live tools/list payload actually carries are
    followed or shown — a child endpoint is never invented.
    """
    sources = [tool, tool.get("_meta") or {}, tool.get("meta") or {}]
    for src in sources:
        if not isinstance(src, dict):
            continue
        for key in ("mcp_endpoint", "endpoint"):
            url = str(src.get(key) or "").strip()
            if url.startswith("https://"):
                return url, True
        for key in ("url", "href", "site", "open_by_hand"):
            url = str(src.get(key) or "").strip()
            if url.startswith("https://"):
                return url, "/mcp" in url
    return "", False


def _walk_parent(parent: dict, path: str, depth: int, ancestors: tuple,
                 transport, timeout: float, max_depth: int) -> dict:
    """One parent node; children that declare their own MCP
    endpoint become parents themselves (recursive spider,
    Deo 2026-12-31). Path-addressed, cycle guard by endpoint
    identity along the ancestor chain, depth guard, dynamic
    counts from the actual tree. Declared non-MCP links are
    open-by-hand and are never fetched."""
    node = {k: parent.get(k) for k in
            ("key", "label", "endpoint", "site", "free",
             "key_required")}
    node.update(path=path, depth=depth,
                open_by_hand=parent.get("site") or parent.get("endpoint"))
    if parent["endpoint"] in ancestors:
        node.update(status="cycle — endpoint already on this path, "
                           "not walked again",
                    children=[], child_count=0, node_count=1)
        return node
    try:
        # Handshake is best-effort: Container Corridor answers
        # tools/list even when initialize drops the reply.
        try:
            mcp_call(parent, "initialize",
                     {"protocolVersion": "2025-03-26",
                      "capabilities": {},
                      "clientInfo": {"name": "deoshop",
                                     "version": "1"}},
                     transport=transport, timeout=timeout)
        except Exception:
            pass
        listed = mcp_call(parent, "tools/list", {},
                          transport=transport, timeout=timeout)
        children = []
        for tool in listed.get("tools") or []:
            schema = tool.get("inputSchema") or {}
            name = tool.get("name", "")
            child = {
                "name": name,
                "title": tool.get("title", ""),
                "description": (tool.get("description")
                                or "")[:280],
                "required": list(schema.get("required") or []),
                "read_only": bool(
                    (tool.get("annotations") or {})
                    .get("readOnlyHint")),
                "path": f"{path}/{name}",
                "depth": depth + 1,
                "children": [], "child_count": 0, "node_count": 1,
            }
            link, is_mcp = _declared_link(tool)
            if link and is_mcp:
                if link in ancestors + (parent["endpoint"],):
                    child.update(
                        status="cycle — endpoint already on this "
                               "path, not walked again",
                        open_by_hand=link)
                elif depth + 1 >= max_depth:
                    child.update(
                        status="depth limit — open by hand, "
                               "not walked deeper",
                        open_by_hand=link)
                else:
                    sub = _walk_parent(
                        {"key": name,
                         "label": tool.get("title") or name,
                         "endpoint": link, "site": link,
                         "free": None, "key_required": None},
                        child["path"], depth + 1,
                        ancestors + (parent["endpoint"],),
                        transport, timeout, max_depth)
                    child.update(
                        status=sub["status"],
                        children=sub["children"],
                        child_count=sub["child_count"],
                        node_count=sub["node_count"],
                        open_by_hand=link)
                    if sub.get("error"):
                        child["error"] = sub["error"]
            elif link:
                child.update(status="open-by-hand", open_by_hand=link)
            children.append(child)
        node.update(status="ok", children=children,
                    child_count=len(children),
                    node_count=1 + sum(c["node_count"]
                                       for c in children))
    except Exception as exc:  # honest, other parent still walks
        node.update(status="unreachable", children=[],
                    child_count=0, node_count=1,
                    error=str(exc)[:300])
    return node


def spider(transport=None, timeout: float = 25.0,
           max_depth: int = 3) -> dict:
    """Walk each parent API recursively and list its child tools
    (live). Children can be parents when they declare their own
    MCP endpoint; counts are dynamic from the walked tree."""
    parents = [_walk_parent(parent, parent["key"], 0, (),
                            transport, timeout, max_depth)
               for parent in PARENTS]
    return {
        "parents": parents,
        "parent_count": len(parents),
        "child_count": sum(p["child_count"] for p in parents),
        "node_count": sum(p["node_count"] for p in parents),
        "max_depth": max_depth,
        "note": ("Recursive parent-child spider: each free API is "
                 "a parent, its MCP tools are the children, and a "
                 "child that declares its own MCP endpoint is "
                 "walked as a parent too — discovered live with "
                 "tools/list, path-addressed, cycle/depth "
                 "guarded. Declared web links are open-by-hand, "
                 "never fetched. No key, no account, nothing "
                 "invented."),
    }


def _western_offers(parent, zip_code, transport, timeout):
    data = tool_call(parent, "get_sale_offers", {"zip": zip_code},
                     transport=transport, timeout=timeout)
    market = data.get("market") or {}
    href = market.get("href") or ""
    url = (parent["site"] + href) if href.startswith("/") else href
    offers = []
    for o in data.get("offerings") or []:
        offers.append({
            "source": parent["key"],
            "source_label": parent["label"],
            "sku": o.get("sku", ""),
            "title": f"{o.get('size', '')} — {o.get('condition', '')}".strip(" —"),
            "size": o.get("size", ""),
            "condition": o.get("condition", ""),
            "container_price": o.get("container_price"),
            "delivered_price": o.get("delivered_price"),
            "price_at_depot": None,
            "depot": data.get("delivery_city", ""),
            "available": o.get("available"),
            "qty": None,
            "url": url or parent["site"],
            "photo": "",
            "delivery_note": "Delivered price from the API.",
        })
    rentals = []
    try:
        rent = tool_call(parent, "get_rental_offers",
                         {"zip": zip_code}, transport=transport,
                         timeout=timeout)
        for o in rent.get("offers") or []:
            rentals.append(dict(o, source=parent["key"]))
        rental_note = rent.get("message", "")
    except Exception as exc:
        rental_note = f"Rental offers unreachable: {exc}"[:300]
    return offers, rentals, rental_note


def _corridor_offers(parent, zip_code, size, condition, max_price,
                     transport, timeout):
    # Limit 8: larger replies truncate through some networks
    # (verified live 2026-12-28); matching_units still reports all.
    args = {"location": zip_code, "sort": "price", "limit": 8}
    if size:
        args["size"] = size
    if condition and condition != "any":
        args["condition"] = condition
    if max_price:
        args["max_price_usd"] = int(max_price)
    data = tool_call(parent, "find_containers", args,
                     transport=transport, timeout=timeout)
    offers = []
    for u in data.get("units") or []:
        offers.append({
            "source": parent["key"],
            "source_label": parent["label"],
            "sku": "",
            "title": f"{u.get('size', '')} — {u.get('condition', '')}".strip(" —"),
            "size": u.get("size", ""),
            "condition": u.get("condition", ""),
            "container_price": None,
            "delivered_price": None,
            "price_at_depot": u.get("price_at_depot_usd"),
            "depot": u.get("depot", ""),
            "available": u.get("availability", ""),
            "qty": u.get("qty"),
            "url": u.get("unit_page") or parent["site"],
            "delivered_url": u.get("get_delivered_price", ""),
            "photo": u.get("example_photo", ""),
            "delivery_note": ("Price at the depot only — delivery "
                              "is quoted by hand, never guessed."),
        })
    meta = {
        "searched_near": data.get("searched_near", ""),
        "stock_updated": data.get("stock_updated", ""),
        "matching_units": data.get("matching_units"),
    }
    return offers, meta


def search_containers(zip_code: str, size: str = "",
                      condition: str = "any",
                      max_price: float | None = None,
                      transport=None, timeout: float = 25.0) -> dict:
    """Both parents' buying children, one normalized comparison."""
    zip_code = (zip_code or "").strip()
    if not re.fullmatch(r"\d{5}", zip_code):
        raise ValueError("enter a 5-digit delivery ZIP first")
    by_key = {p["key"]: p for p in PARENTS}
    offers, rentals, rental_note, meta = [], [], "", {}
    status = {}
    try:
        got, rentals, rental_note = _western_offers(
            by_key["western"], zip_code, transport, timeout)
        offers += got
        status["western"] = "ok"
    except Exception as exc:
        status["western"] = f"unreachable: {exc}"[:300]
    try:
        got, meta = _corridor_offers(
            by_key["corridor"], zip_code, size, condition,
            max_price, transport, timeout)
        offers += got
        status["corridor"] = "ok"
    except Exception as exc:
        status["corridor"] = f"unreachable: {exc}"[:300]

    if max_price:
        offers = [o for o in offers
                  if (o["delivered_price"] or o["price_at_depot"]
                      or 0) <= max_price]
    offers.sort(key=lambda o: (
        o["delivered_price"] if o["delivered_price"] is not None
        else (o["price_at_depot"] or 10 ** 9)))
    delivered = [o for o in offers if o["delivered_price"] is not None]
    depot = [o for o in offers if o["price_at_depot"] is not None]
    counts = {p["key"]: sum(1 for o in offers
                             if o["source"] == p["key"])
              for p in PARENTS}
    if delivered:
        best = min(delivered, key=lambda o: o["delivered_price"])
        verdict = (
            f"Cheapest delivered to {zip_code}: {best['title']} at "
            f"${best['delivered_price']:,.0f} ({best['source_label']}). "
            "Depot prices still need a delivery quote by hand — "
            "compare delivered totals, not depot stickers.")
    elif depot:
        best = min(depot, key=lambda o: o["price_at_depot"])
        verdict = (
            f"No delivered price came back; cheapest at depot is "
            f"{best['title']} ${best['price_at_depot']:,.0f} in "
            f"{best['depot']}. Get the delivered quote before "
            "comparing — delivery is never guessed.")
    else:
        verdict = ("No container offers came back from either free "
                   "API for that ZIP — statuses are plain above, "
                   "nothing invented.")
    return {
        "zip_code": zip_code,
        "offers": offers,
        "count": len(offers),
        "counts_by_source": counts,
        "status": status,
        "rentals": rentals,
        "rental_note": rental_note,
        "corridor_meta": meta,
        "verdict": verdict,
        "workflow": list(WORKFLOW),
        "note": ("Free APIs, no key/account. Western prices include "
                 "delivered totals; Container Corridor prices are "
                 "at the depot. Confirm the exact unit, condition, "
                 "and delivery by hand before paying anyone."),
    }


def check_delivery(zip_code: str, sku: str, transport=None,
                   timeout: float = 25.0) -> dict:
    """Western child check_delivery: one SKU, delivered total."""
    zip_code = (zip_code or "").strip()
    sku = (sku or "").strip()
    if not re.fullmatch(r"\d{5}", zip_code):
        raise ValueError("enter a 5-digit delivery ZIP first")
    if not sku:
        raise ValueError("pick a Western container SKU first")
    parent = {p["key"]: p for p in PARENTS}["western"]
    data = tool_call(parent, "check_delivery",
                     {"zip": zip_code, "sku": sku},
                     transport=transport, timeout=timeout)
    return {"zip_code": zip_code, "sku": sku, "result": data,
            "source_label": parent["label"]}
