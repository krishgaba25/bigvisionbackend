from __future__ import annotations

import asyncio
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING

from app.schemas.discovery import DiscoveredResource, DiscoveredResourceDocument
from app.services.mongo import get_mongo_db


class DiscoveredResourceStore:
    def __init__(self) -> None:
        self._fallback_lock = asyncio.Lock()
        self._fallback_items: dict[str, dict[str, Any]] = {}

    async def ensure_indexes(self) -> None:
        try:
            collection = get_mongo_db()["discovered_resources"]
            await collection.create_index(
                [
                    ("provider", ASCENDING),
                    ("subscription", ASCENDING),
                    ("resource_id", ASCENDING),
                ],
                unique=True,
            )
            await collection.create_index([("resource_type", ASCENDING), ("status", ASCENDING)])
        except RuntimeError:
            return

    async def upsert_many(self, items: list[DiscoveredResource]) -> list[DiscoveredResourceDocument]:
        try:
            collection = get_mongo_db()["discovered_resources"]
            persisted: list[DiscoveredResourceDocument] = []
            for item in items:
                payload = item.model_dump()
                await collection.update_one(
                    {
                        "provider": item.provider,
                        "subscription": item.subscription,
                        "resource_id": item.resource_id,
                    },
                    {"$set": payload},
                    upsert=True,
                )
                saved = await collection.find_one(
                    {
                        "provider": item.provider,
                        "subscription": item.subscription,
                        "resource_id": item.resource_id,
                    }
                )
                parsed = self._parse_doc(saved)
                if parsed is not None:
                    persisted.append(parsed)
            return persisted
        except RuntimeError:
            async with self._fallback_lock:
                for item in items:
                    payload = item.model_dump()
                    existing_key = self._find_fallback_key(
                        provider=item.provider,
                        subscription=item.subscription,
                        resource_id=item.resource_id,
                    )
                    if existing_key is None:
                        payload["_id"] = str(ObjectId())
                        self._fallback_items[payload["_id"]] = payload
                    else:
                        payload["_id"] = existing_key
                        self._fallback_items[existing_key] = payload

                persisted: list[DiscoveredResourceDocument] = []
                for raw in self._fallback_items.values():
                    parsed = self._parse_doc(raw)
                    if parsed is not None:
                        persisted.append(parsed)
                return persisted

    async def find_by_resource(self, *, provider: str, resource_id: str) -> DiscoveredResourceDocument | None:
        try:
            collection = get_mongo_db()["discovered_resources"]
            doc = await collection.find_one({"provider": provider, "resource_id": resource_id})
            return self._parse_doc(doc)
        except RuntimeError:
            async with self._fallback_lock:
                for raw in self._fallback_items.values():
                    if raw.get("provider") == provider and raw.get("resource_id") == resource_id:
                        return self._parse_doc(raw)
                return None

    async def list_resources(self) -> list[DiscoveredResourceDocument]:
        try:
            collection = get_mongo_db()["discovered_resources"]
            docs = await collection.find({}).sort("discovered_at", -1).to_list(length=1000)
            return [parsed for doc in docs if (parsed := self._parse_doc(doc)) is not None]
        except RuntimeError:
            async with self._fallback_lock:
                parsed = [
                    item for raw in self._fallback_items.values() if (item := self._parse_doc(raw)) is not None
                ]
                parsed.sort(key=lambda item: item.discovered_at, reverse=True)
                return parsed

    def _find_fallback_key(self, *, provider: str, subscription: str, resource_id: str) -> str | None:
        for item_id, item in self._fallback_items.items():
            if (
                item.get("provider") == provider
                and item.get("subscription") == subscription
                and item.get("resource_id") == resource_id
            ):
                return item_id
        return None

    @staticmethod
    def _parse_doc(doc: Any) -> DiscoveredResourceDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return DiscoveredResourceDocument.model_validate(serialized)


discovered_resource_store = DiscoveredResourceStore()
