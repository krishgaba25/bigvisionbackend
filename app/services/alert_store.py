from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING

from app.schemas.alerts import AlertDocument, AlertHistoryDocument, AlertRuleDocument
from app.services.mongo import get_mongo_db


class AlertStore:
    def __init__(self) -> None:
        self._fallback_lock = asyncio.Lock()
        self._fallback_rules: dict[str, dict[str, Any]] = {}
        self._fallback_alerts: dict[str, dict[str, Any]] = {}
        self._fallback_history: list[dict[str, Any]] = []

    async def ensure_indexes(self) -> None:
        try:
            rules = get_mongo_db()["alert_rules"]
            alerts = get_mongo_db()["alerts"]
            history = get_mongo_db()["alert_history"]

            await rules.create_index([("kind", ASCENDING)], unique=True)
            await rules.create_index([("enabled", ASCENDING), ("updated_at", DESCENDING)])

            await alerts.create_index([("status", ASCENDING), ("last_seen_at", DESCENDING)])
            await alerts.create_index([("kind", ASCENDING), ("status", ASCENDING), ("last_seen_at", DESCENDING)])
            await alerts.create_index([("application_id", ASCENDING), ("kind", ASCENDING), ("status", ASCENDING)])

            await history.create_index([("alert_id", ASCENDING), ("created_at", DESCENDING)])
            await history.create_index("created_at", expireAfterSeconds=int(timedelta(days=180).total_seconds()))
        except RuntimeError:
            return

    async def list_rules(self) -> list[AlertRuleDocument]:
        try:
            collection = get_mongo_db()["alert_rules"]
            docs = await collection.find({}).sort("kind", 1).to_list(length=200)
            return [parsed for doc in docs if (parsed := self._parse_rule(doc)) is not None]
        except RuntimeError:
            async with self._fallback_lock:
                parsed = [
                    item
                    for raw in self._fallback_rules.values()
                    if (item := self._parse_rule(raw)) is not None
                ]
                parsed.sort(key=lambda item: item.kind)
                return parsed

    async def get_rule_by_kind(self, kind: str) -> AlertRuleDocument | None:
        try:
            collection = get_mongo_db()["alert_rules"]
            doc = await collection.find_one({"kind": kind})
            return self._parse_rule(doc)
        except RuntimeError:
            async with self._fallback_lock:
                for raw in self._fallback_rules.values():
                    if raw.get("kind") == kind:
                        return self._parse_rule(raw)
                return None

    async def get_rule(self, rule_id: str) -> AlertRuleDocument | None:
        try:
            collection = get_mongo_db()["alert_rules"]
            if not ObjectId.is_valid(rule_id):
                return None
            doc = await collection.find_one({"_id": ObjectId(rule_id)})
            return self._parse_rule(doc)
        except RuntimeError:
            async with self._fallback_lock:
                return self._parse_rule(self._fallback_rules.get(rule_id))

    async def upsert_rule(self, payload: dict[str, Any]) -> AlertRuleDocument:
        now = datetime.now(timezone.utc)
        payload["updated_at"] = now
        payload.setdefault("created_at", now)
        kind = str(payload["kind"])
        update_fields = dict(payload)
        update_fields.pop("created_at", None)

        try:
            collection = get_mongo_db()["alert_rules"]
            await collection.update_one({"kind": kind}, {"$set": update_fields, "$setOnInsert": {"created_at": now}}, upsert=True)
            saved = await collection.find_one({"kind": kind})
            parsed = self._parse_rule(saved)
            if parsed is None:
                raise RuntimeError("Unable to load upserted alert rule")
            return parsed
        except RuntimeError:
            async with self._fallback_lock:
                existing_id = None
                for item_id, raw in self._fallback_rules.items():
                    if raw.get("kind") == kind:
                        existing_id = item_id
                        break
                if existing_id is None:
                    existing_id = str(ObjectId())
                    payload["created_at"] = now
                payload["_id"] = existing_id
                self._fallback_rules[existing_id] = payload
                parsed = self._parse_rule(payload)
                if parsed is None:
                    raise RuntimeError("Unable to upsert fallback alert rule")
                return parsed

    async def delete_rule(self, rule_id: str) -> bool:
        try:
            collection = get_mongo_db()["alert_rules"]
            if not ObjectId.is_valid(rule_id):
                return False
            result = await collection.delete_one({"_id": ObjectId(rule_id)})
            return result.deleted_count == 1
        except RuntimeError:
            async with self._fallback_lock:
                return self._fallback_rules.pop(rule_id, None) is not None

    async def find_active_alert(self, *, application_id: str, kind: str) -> AlertDocument | None:
        query = {"application_id": application_id, "kind": kind, "status": {"$in": ["active", "acknowledged"]}}
        try:
            collection = get_mongo_db()["alerts"]
            doc = await collection.find_one(query)
            return self._parse_alert(doc)
        except RuntimeError:
            async with self._fallback_lock:
                for raw in self._fallback_alerts.values():
                    if (
                        raw.get("application_id") == application_id
                        and raw.get("kind") == kind
                        and raw.get("status") in {"active", "acknowledged"}
                    ):
                        return self._parse_alert(raw)
                return None

    async def create_alert(self, payload: dict[str, Any]) -> AlertDocument:
        now = datetime.now(timezone.utc)
        payload.setdefault("first_seen_at", now)
        payload.setdefault("last_seen_at", now)

        try:
            collection = get_mongo_db()["alerts"]
            result = await collection.insert_one(payload)
            saved = await collection.find_one({"_id": result.inserted_id})
            parsed = self._parse_alert(saved)
            if parsed is None:
                raise RuntimeError("Unable to load created alert")
            return parsed
        except RuntimeError:
            async with self._fallback_lock:
                item_id = str(ObjectId())
                payload["_id"] = item_id
                self._fallback_alerts[item_id] = payload
                parsed = self._parse_alert(payload)
                if parsed is None:
                    raise RuntimeError("Unable to create fallback alert")
                return parsed

    async def update_alert(self, alert_id: str, update_fields: dict[str, Any]) -> AlertDocument | None:
        try:
            collection = get_mongo_db()["alerts"]
            if not ObjectId.is_valid(alert_id):
                return None
            await collection.update_one({"_id": ObjectId(alert_id)}, {"$set": update_fields})
            saved = await collection.find_one({"_id": ObjectId(alert_id)})
            return self._parse_alert(saved)
        except RuntimeError:
            async with self._fallback_lock:
                existing = self._fallback_alerts.get(alert_id)
                if existing is None:
                    return None
                existing.update(update_fields)
                self._fallback_alerts[alert_id] = existing
                return self._parse_alert(existing)

    async def get_alert(self, alert_id: str) -> AlertDocument | None:
        try:
            collection = get_mongo_db()["alerts"]
            if not ObjectId.is_valid(alert_id):
                return None
            doc = await collection.find_one({"_id": ObjectId(alert_id)})
            return self._parse_alert(doc)
        except RuntimeError:
            async with self._fallback_lock:
                return self._parse_alert(self._fallback_alerts.get(alert_id))

    async def list_alerts(
        self,
        *,
        status: str,
        severity: str,
        kind: str,
        query: str,
        sort_by: str,
        sort_dir: str,
        page: int,
        page_size: int,
    ) -> dict[str, Any]:
        sort_key = sort_by if sort_by in {"last_seen_at", "first_seen_at", "severity", "kind", "status"} else "last_seen_at"
        sort_value = ASCENDING if sort_dir == "asc" else DESCENDING
        start = (page - 1) * page_size

        mongo_query: dict[str, Any] = {}
        if status != "all":
            mongo_query["status"] = status
        if severity != "all":
            mongo_query["severity"] = severity
        if kind != "all":
            mongo_query["kind"] = kind
        if query:
            mongo_query["$or"] = [
                {"title": {"$regex": query, "$options": "i"}},
                {"message": {"$regex": query, "$options": "i"}},
                {"resource_id": {"$regex": query, "$options": "i"}},
            ]

        try:
            collection = get_mongo_db()["alerts"]
            total = await collection.count_documents(mongo_query)
            docs = await collection.find(mongo_query).sort(sort_key, sort_value).skip(start).limit(page_size).to_list(length=page_size)
            items = [parsed for doc in docs if (parsed := self._parse_alert(doc)) is not None]
            return {"total": int(total), "page": page, "page_size": page_size, "items": items}
        except RuntimeError:
            async with self._fallback_lock:
                rows = [
                    item
                    for raw in self._fallback_alerts.values()
                    if (item := self._parse_alert(raw)) is not None
                    and (status == "all" or item.status == status)
                    and (severity == "all" or item.severity == severity)
                    and (kind == "all" or item.kind == kind)
                    and (
                        not query
                        or query.lower() in item.title.lower()
                        or query.lower() in item.message.lower()
                        or query.lower() in item.resource_id.lower()
                    )
                ]
                rows.sort(
                    key=lambda item: getattr(item, sort_key) if sort_key in {"first_seen_at", "last_seen_at"} else str(getattr(item, sort_key)),
                    reverse=sort_dir != "asc",
                )
                return {"total": len(rows), "page": page, "page_size": page_size, "items": rows[start : start + page_size]}

    async def add_history(self, payload: dict[str, Any]) -> AlertHistoryDocument:
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            collection = get_mongo_db()["alert_history"]
            result = await collection.insert_one(payload)
            saved = await collection.find_one({"_id": result.inserted_id})
            parsed = self._parse_history(saved)
            if parsed is None:
                raise RuntimeError("Unable to load alert history")
            return parsed
        except RuntimeError:
            async with self._fallback_lock:
                payload["_id"] = str(ObjectId())
                self._fallback_history.append(payload)
                parsed = self._parse_history(payload)
                if parsed is None:
                    raise RuntimeError("Unable to create fallback alert history")
                return parsed

    async def list_history(self, alert_id: str) -> list[AlertHistoryDocument]:
        try:
            collection = get_mongo_db()["alert_history"]
            docs = await collection.find({"alert_id": alert_id}).sort("created_at", -1).to_list(length=500)
            return [parsed for doc in docs if (parsed := self._parse_history(doc)) is not None]
        except RuntimeError:
            async with self._fallback_lock:
                rows = [
                    item
                    for raw in self._fallback_history
                    if raw.get("alert_id") == alert_id and (item := self._parse_history(raw)) is not None
                ]
                rows.sort(key=lambda item: item.created_at, reverse=True)
                return rows

    async def stats(self) -> dict[str, Any]:
        since = datetime.now(timezone.utc) - timedelta(hours=24)
        try:
            collection = get_mongo_db()["alerts"]
            active_total = await collection.count_documents({"status": "active"})
            acknowledged_total = await collection.count_documents({"status": "acknowledged"})
            resolved_last_24h = await collection.count_documents({"status": "resolved", "resolved_at": {"$gte": since}})
            by_kind_cursor = collection.aggregate([
                {"$match": {"status": {"$in": ["active", "acknowledged"]}}},
                {"$group": {"_id": "$kind", "count": {"$sum": 1}}},
            ])
            by_kind: dict[str, int] = {}
            async for row in by_kind_cursor:
                by_kind[str(row.get("_id"))] = int(row.get("count", 0))
            return {
                "active_total": int(active_total),
                "acknowledged_total": int(acknowledged_total),
                "resolved_last_24h": int(resolved_last_24h),
                "by_kind": by_kind,
            }
        except RuntimeError:
            async with self._fallback_lock:
                by_kind: dict[str, int] = {}
                active_total = 0
                acknowledged_total = 0
                resolved_last_24h = 0
                for raw in self._fallback_alerts.values():
                    status = str(raw.get("status", "active"))
                    kind = str(raw.get("kind", "ping_failure"))
                    if status == "active":
                        active_total += 1
                        by_kind[kind] = by_kind.get(kind, 0) + 1
                    if status == "acknowledged":
                        acknowledged_total += 1
                        by_kind[kind] = by_kind.get(kind, 0) + 1
                    resolved_at = raw.get("resolved_at")
                    if status == "resolved" and isinstance(resolved_at, datetime) and resolved_at >= since:
                        resolved_last_24h += 1
                return {
                    "active_total": active_total,
                    "acknowledged_total": acknowledged_total,
                    "resolved_last_24h": resolved_last_24h,
                    "by_kind": by_kind,
                }

    @staticmethod
    def _parse_rule(doc: Any) -> AlertRuleDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return AlertRuleDocument.model_validate(serialized)

    @staticmethod
    def _parse_alert(doc: Any) -> AlertDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return AlertDocument.model_validate(serialized)

    @staticmethod
    def _parse_history(doc: Any) -> AlertHistoryDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return AlertHistoryDocument.model_validate(serialized)


alert_store = AlertStore()
