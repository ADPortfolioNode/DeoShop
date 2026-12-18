"""Source adapters behind one interface + factory.

Strategy/adapter pattern where it genuinely helps: each marketplace
source is an adapter with the same contract, created through one
factory. V1 adapters honestly record the buyer-search request — no
live marketplace API is called and no buyers are invented. A live
adapter later implements the same contract without route changes.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceAdapter:
    key: str
    label: str

    def plan_search(self, item: dict) -> dict:
        """What a buyer search on this source means today (honest V1)."""
        return {
            "source": self.key,
            "label": self.label,
            "status": "recorded",
            "live": False,
            "note": (
                f"Buyer search recorded for {self.label}. Live wiring is V2 — "
                "check this source by hand for now; no buyers were invented."
            ),
        }


_ADAPTERS = {
    "facebook_marketplace": SourceAdapter("facebook_marketplace", "Facebook Marketplace"),
    "craigslist": SourceAdapter("craigslist", "Craigslist"),
    "ebay": SourceAdapter("ebay", "eBay"),
    "google_shopping": SourceAdapter("google_shopping", "Google Shopping"),
}


def create_source(key: str) -> SourceAdapter:
    """Factory: one place that knows every source adapter."""
    try:
        return _ADAPTERS[key]
    except KeyError:
        raise ValueError(f"unknown source: {key}") from None


def known_sources() -> list[str]:
    return list(_ADAPTERS)


def plan_searches(item: dict, source_keys: list[str]) -> list[dict]:
    return [create_source(k).plan_search(item) for k in source_keys if k in _ADAPTERS]
