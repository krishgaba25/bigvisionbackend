from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING

from app.schemas.monitoring import (
    MonitoringCheckResult,
    MonitoringMetricDocument,
    MonitoringStateDocument,
)
from app.services.mongo import get_mongo_db


class MonitoringStore:
    def __init__(self) -> None:
        self._fallback_lock = asyncio.Lock()
        self._fallback_metrics: list[dict[str, Any]] = []
        self._fallback_states: dict[str, dict[str, Any]] = {}

    async def ensure_indexes(self) -> None:
        try:
            metrics = get_mongo_db()["monitoring_metrics"]
            states = get_mongo_db()["monitoring_states"]

            await metrics.create_index(
                [("application_id", ASCENDING), ("check_type", ASCENDING), ("recorded_at", DESCENDING)]
            )
            await metrics.create_index([("check_type", ASCENDING), ("status", ASCENDING), ("recorded_at", DESCENDING)])
            # 90-day retention for high-volume metric history.
            await metrics.create_index("recorded_at", expireAfterSeconds=int(timedelta(days=90).total_seconds()))

            await states.create_index([("application_id", ASCENDING), ("check_type", ASCENDING)], unique=True)
            await states.create_index([("status", ASCENDING), ("updated_at", DESCENDING)])
        except RuntimeError:
            return

    async def record_result(
        self,
        *,
        application_id: str,
        resource_id: str,
        result: MonitoringCheckResult,
    ) -> None:
        now = datetime.now(timezone.utc)
        metric_doc = {
            "application_id": application_id,
            "resource_id": resource_id,
            "check_type": result.check_type,
            "status": result.status,
            "latency_ms": result.latency_ms,
            "message": result.message,
            "details": result.details,
            "recorded_at": now,
        }
        state_doc = {
            "application_id": application_id,
            "resource_id": resource_id,
            "check_type": result.check_type,
            "status": result.status,
            "latency_ms": result.latency_ms,
            "message": result.message,
            "details": result.details,
            "updated_at": now,
        }

        try:
            metrics = get_mongo_db()["monitoring_metrics"]
            states = get_mongo_db()["monitoring_states"]
            await metrics.insert_one(metric_doc)
            await states.update_one(
                {"application_id": application_id, "check_type": result.check_type},
                {"$set": state_doc},
                upsert=True,
            )
        except RuntimeError:
            async with self._fallback_lock:
                metric_doc["_id"] = str(ObjectId())
                state_key = f"{application_id}:{result.check_type}"
                state_doc["_id"] = state_key
                self._fallback_metrics.append(metric_doc)
                self._fallback_states[state_key] = state_doc

        # Keep alert evaluation side effects after metric/state writes.
        from app.services.alert_engine_service import alert_engine_service

        await alert_engine_service.process_monitoring_result(
            application_id=application_id,
            resource_id=resource_id,
            result=result,
        )

    async def list_latest_states(self) -> list[MonitoringStateDocument]:
        try:
            states = get_mongo_db()["monitoring_states"]
            docs = await states.find({}).sort("updated_at", -1).to_list(length=5000)
            return [parsed for doc in docs if (parsed := self._parse_state(doc)) is not None]
        except RuntimeError:
            async with self._fallback_lock:
                parsed = [
                    item
                    for raw in self._fallback_states.values()
                    if (item := self._parse_state(raw)) is not None
                ]
                parsed.sort(key=lambda item: item.updated_at, reverse=True)
                return parsed

    async def list_metrics_for_application(
        self,
        *,
        application_id: str,
        check_type: str | None = None,
        limit: int = 100,
    ) -> list[MonitoringMetricDocument]:
        safe_limit = max(1, min(limit, 1000))
        query: dict[str, Any] = {"application_id": application_id}
        if check_type is not None:
            query["check_type"] = check_type

        try:
            metrics = get_mongo_db()["monitoring_metrics"]
            docs = await metrics.find(query).sort("recorded_at", -1).to_list(length=safe_limit)
            return [parsed for doc in docs if (parsed := self._parse_metric(doc)) is not None]
        except RuntimeError:
            async with self._fallback_lock:
                filtered = [
                    raw
                    for raw in self._fallback_metrics
                    if raw.get("application_id") == application_id
                    and (check_type is None or raw.get("check_type") == check_type)
                ]
                filtered.sort(key=lambda item: item.get("recorded_at", datetime.min.replace(tzinfo=timezone.utc)), reverse=True)
                parsed = [
                    item
                    for raw in filtered[:safe_limit]
                    if (item := self._parse_metric(raw)) is not None
                ]
                return parsed

    @staticmethod
    def _parse_metric(doc: Any) -> MonitoringMetricDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return MonitoringMetricDocument.model_validate(serialized)

    @staticmethod
    def _parse_state(doc: Any) -> MonitoringStateDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return MonitoringStateDocument.model_validate(serialized)


monitoring_store = MonitoringStore()
