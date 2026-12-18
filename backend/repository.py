"""Repository pattern — one data-access seam over the JSON store.

Routes and scoring depend on these repositories, not on file layout.
Swapping JSON for a database later touches this file and store.py,
not the API. Less-is-more: thin, explicit, no generic magic.
"""

from __future__ import annotations

from . import store


class ItemRepository:
    def list_enriched(self) -> list[dict]:
        return store.list_enriched()

    def get(self, item_id: str) -> dict | None:
        return store.get_item(item_id)

    def add(self, data: dict) -> dict:
        return store.add_item(data)

    def update(self, item_id: str, patch: dict) -> dict | None:
        return store.update_item(item_id, patch)

    def delete(self, item_id: str) -> bool:
        return store.delete_item(item_id)


class BuyerRepository:
    def list_for_item(self, item_id: str) -> list[dict]:
        return store.list_buyers(item_id)

    def list_all(self) -> list[dict]:
        return store.list_all_buyers()

    def add(self, item_id: str, data: dict) -> dict:
        return store.add_buyer(item_id, data)


class SearchRepository:
    def list_all(self) -> list[dict]:
        return store.list_searches()

    def add(self, item_id: str, sources: list[str]) -> dict:
        return store.add_search(item_id, sources)


class ConfigRepository:
    def get(self) -> dict:
        return store.get_config()

    def save(self, cfg: dict) -> dict:
        return store.save_config(cfg)
