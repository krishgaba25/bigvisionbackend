from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING

from app.schemas.integrations import CloudIntegrationDocument
from app.services.mongo import get_mongo_db


class CloudIntegrationStore:
    def __init__(self) -> None:
        self._fallback_lock = asyncio.Lock()
        self._fallback_items: dict[str, dict[str, Any]] = {}

    async def ensure_indexes(self) -> None:
        try:
            collection = get_mongo_db()["cloud_integrations"]
            await collection.create_index(
                [
                    ("provider", ASCENDING),
                    ("tenant_id", ASCENDING),
                    ("subscription_id", ASCENDING),
                    ("client_id", ASCENDING),
                ],
                unique=True,
            )
            await collection.create_index([("provider", ASCENDING), ("status", ASCENDING)])
        except RuntimeError:
            return

    async def create_integration(
        self,
        *,
        provider: str,
        tenant_id: str,
        subscription_id: str,
        client_id: str,
        encrypted_client_secret: str,
        status: str,
    ) -> CloudIntegrationDocument:
        now = datetime.now(timezone.utc)
        payload = {
            "provider": provider,
            "tenant_id": tenant_id,
            "subscription_id": subscription_id,
            "client_id": client_id,
            "client_secret": encrypted_client_secret,
            "status": status,
            "last_connection": now if status == "connected" else None,
            "created_at": now,
            "updated_at": now,
        }
        try:
            collection = get_mongo_db()["cloud_integrations"]
            existing = await collection.find_one(
                {
                    "provider": provider,
                    "tenant_id": tenant_id,
                    "subscription_id": subscription_id,
                    "client_id": client_id,
                }
            )
            if existing is not None:
                raise ValueError("Integration already exists")
            result = await collection.insert_one(payload)
            saved = await collection.find_one({"_id": result.inserted_id})
            item = self._parse_doc(saved)
            if item is None:
                raise RuntimeError("Unable to load created integration")
            return item
        except RuntimeError:
            async with self._fallback_lock:
                for existing in self._fallback_items.values():
                    if (
                        existing.get("provider") == provider
                        and existing.get("tenant_id") == tenant_id
                        and existing.get("subscription_id") == subscription_id
                        and existing.get("client_id") == client_id
                    ):
                        raise ValueError("Integration already exists")
                item_id = str(ObjectId())
                payload["_id"] = item_id
                self._fallback_items[item_id] = payload
                item = self._parse_doc(payload)
                if item is None:
                    raise RuntimeError("Unable to store fallback integration")
                return item

    async def list_integrations(self) -> list[CloudIntegrationDocument]:
        try:
            collection = get_mongo_db()["cloud_integrations"]
            docs = await collection.find({}).sort("created_at", -1).to_list(length=500)
            return [parsed for doc in docs if (parsed := self._parse_doc(doc)) is not None]
        except RuntimeError:
            async with self._fallback_lock:
                parsed_items = [
                    parsed
                    for item in self._fallback_items.values()
                    if (parsed := self._parse_doc(item)) is not None
                ]
                parsed_items.sort(key=lambda item: item.created_at, reverse=True)
                return parsed_items

    async def delete_integration(self, integration_id: str) -> bool:
        try:
            collection = get_mongo_db()["cloud_integrations"]
            if not ObjectId.is_valid(integration_id):
                return False
            result = await collection.delete_one({"_id": ObjectId(integration_id)})
            return result.deleted_count == 1
        except RuntimeError:
            async with self._fallback_lock:
                return self._fallback_items.pop(integration_id, None) is not None

    @staticmethod
    def _parse_doc(doc: Any) -> CloudIntegrationDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return CloudIntegrationDocument.model_validate(serialized)


cloud_integration_store = CloudIntegrationStore()
