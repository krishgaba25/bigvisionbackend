from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING

from app.schemas.applications import ApplicationDocument, ApplicationRegisterRequest, ApplicationUpdateRequest
from app.services.mongo import get_mongo_db


class ApplicationStore:
    def __init__(self) -> None:
        self._fallback_lock = asyncio.Lock()
        self._fallback_items: dict[str, dict[str, Any]] = {}

    async def ensure_indexes(self) -> None:
        try:
            collection = get_mongo_db()["applications"]
            await collection.create_index([("resource_id", ASCENDING)], unique=True)
            await collection.create_index([("provider", ASCENDING), ("resource_type", ASCENDING)])
            await collection.create_index([("status", ASCENDING)])
        except RuntimeError:
            return

    async def list_applications(self) -> list[ApplicationDocument]:
        try:
            collection = get_mongo_db()["applications"]
            docs = await collection.find({}).sort("created_at", -1).to_list(length=500)
            return [parsed for doc in docs if (parsed := self._parse_doc(doc)) is not None]
        except RuntimeError:
            async with self._fallback_lock:
                parsed = [
                    item for raw in self._fallback_items.values() if (item := self._parse_doc(raw)) is not None
                ]
                parsed.sort(key=lambda item: item.created_at, reverse=True)
                return parsed

    async def create_application(self, payload: ApplicationRegisterRequest) -> ApplicationDocument:
        now = datetime.now(timezone.utc)
        document = payload.model_dump()
        document["created_at"] = now
        document["updated_at"] = now

        try:
            collection = get_mongo_db()["applications"]
            existing = await collection.find_one({"resource_id": payload.resource_id})
            if existing is not None:
                raise ValueError("Application already registered for this resource")
            result = await collection.insert_one(document)
            saved = await collection.find_one({"_id": result.inserted_id})
            parsed = self._parse_doc(saved)
            if parsed is None:
                raise RuntimeError("Unable to load created application")
            return parsed
        except RuntimeError:
            async with self._fallback_lock:
                for item in self._fallback_items.values():
                    if item.get("resource_id") == payload.resource_id:
                        raise ValueError("Application already registered for this resource")
                item_id = str(ObjectId())
                document["_id"] = item_id
                self._fallback_items[item_id] = document
                parsed = self._parse_doc(document)
                if parsed is None:
                    raise RuntimeError("Unable to create fallback application")
                return parsed

    async def update_application(self, application_id: str, payload: ApplicationUpdateRequest) -> ApplicationDocument | None:
        update_fields = payload.model_dump(exclude_none=True)
        update_fields["updated_at"] = datetime.now(timezone.utc)

        try:
            collection = get_mongo_db()["applications"]
            if not ObjectId.is_valid(application_id):
                return None
            result = await collection.update_one(
                {"_id": ObjectId(application_id)},
                {"$set": update_fields},
            )
            if result.matched_count == 0:
                return None
            saved = await collection.find_one({"_id": ObjectId(application_id)})
            return self._parse_doc(saved)
        except RuntimeError:
            async with self._fallback_lock:
                existing = self._fallback_items.get(application_id)
                if existing is None:
                    return None
                existing.update(update_fields)
                self._fallback_items[application_id] = existing
                return self._parse_doc(existing)

    async def delete_application(self, application_id: str) -> bool:
        try:
            collection = get_mongo_db()["applications"]
            if not ObjectId.is_valid(application_id):
                return False
            result = await collection.delete_one({"_id": ObjectId(application_id)})
            return result.deleted_count == 1
        except RuntimeError:
            async with self._fallback_lock:
                return self._fallback_items.pop(application_id, None) is not None

    @staticmethod
    def _parse_doc(doc: Any) -> ApplicationDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return ApplicationDocument.model_validate(serialized)


application_store = ApplicationStore()
