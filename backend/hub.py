"""DeoShop hub — one simplified buy/sell spine (Deo 2026-12-28).

Review of the whole build found the money loop already exists but
is scattered across many search cards (repetition = complexity =
regression surface). The redesign keeps every workflow and folds
them onto ONE spine, favoring design + agentic patterns:

  FIND -> RATE -> SELECT -> BUYERS -> PAY (PayPal) -> LEDGER

- Parent-child APIs: each source is a parent, its tools/endpoints
  are children; the concierge (agent) routes to the right child.
- One pricing brain: cost floor, keystone retail, wholesale
  cost+$5, likely keep — never guessed.
- One payment rail: PayPal.Me link with the amount in it, built
  from config seller.paypal_me. No credentials in the app, no
  payment claimed until Deo verifies it in PayPal, outreach
  still needs his exact-text approval.
- Honest badges everywhere: LIVE / OPEN BY HAND / NEEDS KEY /
  NOT DECODED. Nothing invented.

This module is pure data + link building; existing workflows keep
working untouched underneath (zero-regression redesign).
"""

from __future__ import annotations

import re

SPINE = [
    {"key": "find", "label": "Find", "plain":
        "Free first, then live sources: your store, salepoints, "
        "gov auctions, shipping containers, flip resources."},
    {"key": "rate", "label": "Rate", "plain":
        "One pricing brain scores likely keep, chance, flip rate. "
        "Cost floor never guessed."},
    {"key": "select", "label": "Select", "plain":
        "Tick winners into the flip cart; totals and cart rate "
        "read back before money moves."},
    {"key": "buyers", "label": "Buyers", "plain":
        "Retail, wholesale (cost + $5), bulk, merchants. Drafts "
        "prepared; nothing sends without exact-text approval."},
    {"key": "pay", "label": "Pay — PayPal", "plain":
        "Buyer pays the PayPal.Me link with the amount in it. "
        "Verify in PayPal before shipping anything."},
    {"key": "ledger", "label": "Ledger", "plain":
        "Append-only money ledger records in/out; keep is proven, "
        "not claimed."},
]

# API appropriateness: parent -> children, fit for the buy workflow.
APIS = [
    {"parent": "Western Container Sales MCP", "fit": "containers",
     "access": "free, no key", "badge": "LIVE",
     "children": ["find_market", "get_sale_offers",
                  "check_delivery", "get_rental_offers"],
     "why": "Delivered container prices by ZIP — buy decision "
            "in one call."},
    {"parent": "Container Corridor MCP", "fit": "containers",
     "access": "free, no key", "badge": "LIVE",
     "children": ["find_containers", "storage_advisor",
                  "reefer_advisor", "delivery_site_check",
                  "request_delivered_price"],
     "why": "Depot stock/prices; delivery quoted by hand, "
            "never guessed."},
    {"parent": "Printful", "fit": "retail cost",
     "access": "token in local .env", "badge": "NEEDS TOKEN",
     "children": ["sync-costs", "printful-cost"],
     "why": "Real cost = Printful.com price; wholesale = cost+$5."},
    {"parent": "StainlessDeoism WooCommerce feed", "fit": "retail",
     "access": "public, no login", "badge": "LIVE",
     "children": ["autoload"],
     "why": "Your own products/prices load in place, no dupes."},
    {"parent": "Salepoints / resale sources", "fit": "find + rate",
     "access": "mixed live/open-by-hand", "badge": "LIVE + BY HAND",
     "children": ["salepoints/search", "resale/board",
                  "deliverable/find", "workflow/search"],
     "why": "Live asking prices prove demand; login-walled "
            "channels open by hand."},
    {"parent": "GovAuctions / GSA", "fit": "buy surplus",
     "access": "free key for comps", "badge": "NEEDS KEY (comps)",
     "children": ["govauctions/search"],
     "why": "Bid ceiling from sold comps; bid by hand, never "
            "auto-bid."},
    {"parent": "PayPal.Me", "fit": "get paid",
     "access": "your PayPal.Me name in Config", "badge": "LINK",
     "children": ["payment-link"],
     "why": "Amount-in-link payment, no credentials in app, "
            "verify receipt in PayPal before shipping."},
    {"parent": "Facebook reel resource", "fit": "lead",
     "access": "not connected", "badge": "OPEN BY HAND",
     "children": ["flip-resources"],
     "why": "Undecoded lead; nothing claimed, work it by hand."},
]

SIMPLIFICATIONS = [
    "One spine (Find→Rate→Select→Buyers→Pay→Ledger) replaces "
    "scattered search cards as the mental model; cards fold "
    "under their spine step, nothing removed.",
    "Parent-child registry: every API named once with fit, "
    "access, badge, children — the concierge routes, Deo taps "
    "one button.",
    "One pricing brain (pricing.py) for retail/wholesale/flip; "
    "no second formula anywhere.",
    "One payment rail (PayPal.Me link); no checkout code, no "
    "credentials, no fake paid state.",
    "Agentic pattern: concierge typed=voice=tap, same handlers; "
    "agent prepares, Deo approves exact text, ledger proves.",
]


def clean_paypal_me(value: str) -> str:
    """Accept a handle or a paypal.me URL; return the handle."""
    v = (value or "").strip()
    v = re.sub(r"^https?://(www\.)?paypal\.me/", "", v, flags=re.I)
    v = v.strip("/").split("/")[0]
    return v if re.fullmatch(r"[A-Za-z0-9]{1,20}", v or "") else ""


def payment_link(paypal_me: str, amount: float | None = None,
                 label: str = "") -> dict:
    """PayPal.Me amount link + exact-text draft. Never sent here."""
    if amount is not None and amount <= 0:
        raise ValueError("amount must be above zero")
    handle = clean_paypal_me(paypal_me)
    if not handle:
        return {
            "ready": False, "url": "",
            "status": "NEEDS SETUP",
            "plain": ("Add your PayPal.Me name in Config "
                      "(seller profile) — claim it free at "
                      "paypal.me — then payment links build "
                      "themselves. No link is invented."),
            "draft": "",
        }
    url = f"https://paypal.me/{handle}"
    if amount is not None:
        url += f"/{amount:.2f}USD"
    amount_text = f"${amount:,.2f}" if amount is not None else ""
    draft = (
        f"Hello,\n\n"
        + (f"Payment for {label}: {amount_text}.\n" if label
           and amount_text else
           f"Payment: {amount_text}.\n" if amount_text else "")
        + f"You can pay securely with PayPal here: {url}\n\n"
        "Thank you,\nAnthony Dickerson")
    return {
        "ready": True, "url": url, "handle": handle,
        "amount": amount, "label": label,
        "status": "LINK READY — NOT SENT, NOT PAID",
        "plain": ("Send this link only with your exact-text "
                  "approval. The amount is pre-filled but the "
                  "buyer can edit it — verify the exact amount "
                  "in PayPal before shipping."),
        "draft": draft,
    }


def hub(config: dict) -> dict:
    seller = (config or {}).get("seller") or {}
    pay = payment_link(seller.get("paypal_me", ""))
    return {
        "spine": SPINE,
        "spine_count": len(SPINE),
        "apis": APIS,
        "api_count": len(APIS),
        "child_count": sum(len(a["children"]) for a in APIS),
        "simplifications": SIMPLIFICATIONS,
        "payment": pay,
        "money_rule": ("No money in until buyers are found; "
                       "wholesale = cost + $5, never break the "
                       "cost floor; PayPal verified before "
                       "shipping; ledger proves the keep."),
    }
