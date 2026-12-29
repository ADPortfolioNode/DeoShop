"""Deo 2026-12-28: add flip-buying resource (Facebook reel).

Facebook is not connected, so the reel is NOT decoded: saved as an
OPEN BY HAND resource with the buying workflow, nothing claimed.
"""
from pathlib import Path

from backend import flip_resources

APP = (Path(__file__).parent.parent / "frontend/src/App.jsx").read_text()
REEL = "https://www.facebook.com/share/r/1FhBPDHm2g/"


def test_reel_saved_open_by_hand_not_decoded():
    out = flip_resources.flip_resources()
    assert out["count"] == len(out["resources"]) >= 1
    reel = [r for r in out["resources"] if r["url"] == REEL]
    assert len(reel) == 1
    r = reel[0]
    assert r["decoded"] is False
    assert "OPEN BY HAND" in r["badge"] and "NOT DECODED" in r["badge"]
    assert "not connected" in r["note"]
    assert "nothing" in r["note"] and "invented" in r["note"]


def test_workflow_hands_off_to_step1_scoring_and_buyers():
    r = flip_resources.flip_resources()["resources"][0]
    joined = " ".join(r["workflow"])
    assert "Open the reel by hand" in joined
    assert "Step 1" in joined and "scored" in joined
    assert "likely keep" in joined and "never guessed" in joined
    assert "Step 3 finds buyers" in joined


def test_endpoint_and_step1_card_rendered():
    from fastapi.testclient import TestClient
    from backend.main import app
    res = TestClient(app).get("/api/flip-resources")
    assert res.status_code == 200
    body = res.json()
    assert body["count"] == len(body["resources"])
    assert any(r["url"] == REEL for r in body["resources"])
    assert "FlipBuyingResources" in APP
    assert "Flip buying resources" in APP
    assert "Open resource by hand" in APP
    assert "<FlipBuyingResources />" in APP
