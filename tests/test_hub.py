"""Deo 2026-12-28: hub redesign — one spine, PayPal payment.

Find -> Rate -> Select -> Buyers -> Pay (PayPal.Me) -> Ledger.
Parent-child API registry with fit/access/badge. Payment link is
built, never sent, never claimed paid; no handle = no link.
"""
from pathlib import Path

import pytest

from backend import hub

APP = (Path(__file__).parent.parent / "frontend/src/App.jsx").read_text()
CONCIERGE = (Path(__file__).parent.parent
             / "frontend/src/concierge.js").read_text()


def test_spine_and_api_registry_dynamic_counts():
    out = hub.hub({"seller": {}})
    assert [s["key"] for s in out["spine"]] == [
        "find", "rate", "select", "buyers", "pay", "ledger"]
    assert out["spine_count"] == len(out["spine"])
    assert out["api_count"] == len(out["apis"])
    assert out["child_count"] == sum(
        len(a["children"]) for a in out["apis"])
    parents = {a["parent"] for a in out["apis"]}
    assert any("Western" in p for p in parents)
    assert any("Corridor" in p for p in parents)
    assert any("PayPal" in p for p in parents)
    assert all(a["badge"] and a["fit"] and a["why"]
               for a in out["apis"])
    assert "cost + $5" in out["money_rule"]


def test_payment_link_needs_setup_never_invented():
    out = hub.payment_link("", amount=25, label="Deposit")
    assert out["ready"] is False and out["url"] == ""
    assert "NEEDS SETUP" in out["status"]
    assert hub.clean_paypal_me("https://paypal.me/DeoShop1/") == "DeoShop1"
    assert hub.clean_paypal_me("bad name!") == ""


def test_payment_link_amount_draft_not_sent_not_paid():
    out = hub.payment_link("DeoShop1", amount=2144,
                           label="20ft container")
    assert out["ready"] is True
    assert out["url"] == "https://paypal.me/DeoShop1/2144.00USD"
    assert "NOT SENT, NOT PAID" in out["status"]
    assert "verify" in out["plain"].lower()
    assert out["url"] in out["draft"]
    assert "Anthony Dickerson" in out["draft"]
    with pytest.raises(ValueError):
        hub.payment_link("DeoShop1", amount=0)


def test_endpoints_and_money_hub_card_and_concierge():
    from fastapi.testclient import TestClient
    from backend.main import app
    client = TestClient(app)
    body = client.get("/api/hub").json()
    assert body["spine_count"] == len(body["spine"]) >= 1
    # Seed config has no PayPal.Me handle: honest needs-setup.
    pay = client.post("/api/hub/payment-link",
                      json={"amount": 25, "label": "Test"}).json()
    assert pay["ready"] is False and pay["url"] == ""
    bad = client.post("/api/hub/payment-link",
                      json={"amount": -1})
    assert bad.status_code == 400
    assert "MoneyHub" in APP and "<MoneyHub />" in APP
    assert "Build PayPal payment link" in APP
    assert "PayPal.Me name" in APP
    assert '"paylink"' in CONCIERGE and '"hub"' in CONCIERGE
