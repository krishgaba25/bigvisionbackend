from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING

from app.schemas.admin_audit import AdminAuditLogDocument
from app.services.mongo import get_mongo_db


class AdminAuditStore:
    def __init__(self) -> None:
        self._fallback_lock = asyncio.Lock()
        self._fallback_items: dict[str, dict[str, Any]] = {}

    async def ensure_indexes(self) -> None:
        try:
            collection = get_mongo_db()["admin_audit_logs"]
            await collection.create_index([("actor_email", ASCENDING), ("created_at", DESCENDING)])
            await collection.create_index([("action", ASCENDING), ("created_at", DESCENDING)])
            await collection.create_index([("target", ASCENDING), ("created_at", DESCENDING)])
        except RuntimeError:
            return

    async def record_action(
        self,
        *,
        actor_email: str,
        action: str,
        target: str,
        metadata: dict[str, Any] | None = None,
    ) -> AdminAuditLogDocument:
        payload = {
            "actor_email": actor_email,
            "action": action,
            "target": target,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc),
        }

        try:
            collection = get_mongo_db()["admin_audit_logs"]
            result = await collection.insert_one(payload)
            saved = await collection.find_one({"_id": result.inserted_id})
            parsed = self._parse_doc(saved)
            if parsed is None:
                raise RuntimeError("Unable to load audit log")
            return parsed
        except RuntimeError:
            async with self._fallback_lock:
                item_id = str(ObjectId())
                payload["_id"] = item_id
                self._fallback_items[item_id] = payload
                parsed = self._parse_doc(payload)
                if parsed is None:
                    raise RuntimeError("Unable to save fallback audit log")
                return parsed

    async def list_recent(self, limit: int = 50) -> list[AdminAuditLogDocument]:
        safe_limit = max(1, min(limit, 500))
        try:
            collection = get_mongo_db()["admin_audit_logs"]
            docs = await collection.find({}).sort("created_at", -1).to_list(length=safe_limit)
            return [parsed for doc in docs if (parsed := self._parse_doc(doc)) is not None]
        except RuntimeError:
            async with self._fallback_lock:
                parsed = [
                    item for raw in self._fallback_items.values() if (item := self._parse_doc(raw)) is not None
                ]
                parsed.sort(key=lambda item: item.created_at, reverse=True)
                return parsed[:safe_limit]

    @staticmethod
    def _parse_doc(doc: Any) -> AdminAuditLogDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return AdminAuditLogDocument.model_validate(serialized)


admin_audit_store = AdminAuditStore()
