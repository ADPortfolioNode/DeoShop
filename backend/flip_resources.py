"""Flip-buying resources Deo sends in (Deo 2026-12-28).

A resource is a lead to work by hand, never decoded content we do
not have. The Facebook reel below cannot be decoded here — Facebook
is not connected — so no reel content, product, price, or seller is
claimed or invented. It is saved as an OPEN BY HAND resource with
the buying workflow attached: open it, note what it shows, bring
the item back into Step 1, score the keep before any money moves.
"""

from __future__ import annotations

_RESOURCES = [
    {
        "key": "facebook-reel-1FhBPDHm2g",
        "title": "Flip buying resource — Facebook reel",
        "kind": "facebook_reel",
        "url": "https://www.facebook.com/share/r/1FhBPDHm2g/",
        "badge": "OPEN BY HAND — NOT DECODED",
        "decoded": False,
        "note": (
            "Facebook is not connected here, so this reel was not "
            "decoded and nothing in it is claimed — no product, "
            "price, or seller invented. Open it by hand, see what "
            "it points at, then work the steps below."
        ),
        "workflow": [
            "Open the reel by hand and note the item, source, and "
            "asking price it shows.",
            "Bring that item into Step 1: search it in Get products "
            "or paste the listing so it is scored.",
            "Check likely keep before buying — buy-in, fees, and "
            "the cost floor are never guessed.",
            "Select it in Step 2, then Step 3 finds buyers "
            "(retail, wholesale, bulk, merchants) before money moves.",
        ],
    },
]


def flip_resources() -> dict:
    """All flip-buying resources, dynamic count, honest badges."""
    return {
        "resources": [dict(r, workflow=list(r["workflow"]))
                      for r in _RESOURCES],
        "count": len(_RESOURCES),
        "note": (
            "Resources are leads to open by hand. Undecoded "
            "resources claim nothing — score the item in Step 1 "
            "before buying."
        ),
    }
