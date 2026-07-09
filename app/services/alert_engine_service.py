from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.service_errors import bad_request, not_found
from app.schemas.alerts import (
    AlertAcknowledgeRequest,
    AlertDocument,
    AlertHistoryResponse,
    AlertKind,
    AlertListResponse,
    AlertResolveRequest,
    AlertResponse,
    AlertRuleCreateRequest,
    AlertRuleDocument,
    AlertRuleListResponse,
    AlertRuleResponse,
    AlertRuleUpdateRequest,
    AlertStatsResponse,
)
from app.schemas.monitoring import MonitoringCheckResult
from app.services.alert_notification_service import alert_notification_service
from app.services.alert_store import alert_store
from app.services.monitoring_store import monitoring_store


DEFAULT_RULES: dict[str, dict[str, Any]] = {
    "ping_failure": {
        "name": "Ping Failure",
        "description": "Open alert when ping checks fail.",
        "severity": "critical",
        "threshold_value": None,
        "comparator": "gte",
        "consecutive_failures": 2,
    },
    "cpu_high": {
        "name": "CPU High",
        "description": "Open alert when node CPU exceeds threshold.",
        "severity": "high",
        "threshold_value": 85,
        "comparator": "gte",
        "consecutive_failures": 1,
    },
    "memory_high": {
        "name": "Memory High",
        "description": "Open alert when node memory exceeds threshold.",
        "severity": "high",
        "threshold_value": 90,
        "comparator": "gte",
        "consecutive_failures": 1,
    },
    "node_down": {
        "name": "Node Down",
        "description": "Open alert when node is not ready/down.",
        "severity": "critical",
        "threshold_value": None,
        "comparator": "gte",
        "consecutive_failures": 1,
    },
    "pod_crashloopbackoff": {
        "name": "Pod CrashLoopBackOff",
        "description": "Open alert when pod enters CrashLoopBackOff.",
        "severity": "high",
        "threshold_value": None,
        "comparator": "gte",
        "consecutive_failures": 1,
    },
    "certificate_expiry": {
        "name": "Certificate Expiry",
        "description": "Open alert when certificate is near expiry.",
        "severity": "high",
        "threshold_value": 30,
        "comparator": "lte",
        "consecutive_failures": 1,
    },
    "sql_down": {
        "name": "SQL Down",
        "description": "Open alert when SQL endpoint is unavailable.",
        "severity": "critical",
        "threshold_value": None,
        "comparator": "gte",
        "consecutive_failures": 1,
    },
}


class AlertEngineService:
    def __init__(self) -> None:
        self._defaults_seeded = False

    async def ensure_default_rules(self) -> None:
        if self._defaults_seeded:
            return
        for kind, config in DEFAULT_RULES.items():
            await alert_store.upsert_rule({"kind": kind, "enabled": True, **config})
        self._defaults_seeded = True

    async def list_rules(self) -> AlertRuleListResponse:
        await self.ensure_default_rules()
        rules = await alert_store.list_rules()
        return AlertRuleListResponse(total=len(rules), items=[self._to_rule_response(item) for item in rules])

    async def create_or_update_rule(self, payload: AlertRuleCreateRequest) -> AlertRuleResponse:
        await self.ensure_default_rules()
        saved = await alert_store.upsert_rule(payload.model_dump())
        return self._to_rule_response(saved)

    async def update_rule(self, rule_id: str, payload: AlertRuleUpdateRequest) -> AlertRuleResponse:
        await self.ensure_default_rules()
        existing = await alert_store.get_rule(rule_id)
        if existing is None:
            raise not_found("Alert rule not found", code="alert_rule_not_found")

        merged = existing.model_dump(by_alias=False)
        merged.update(payload.model_dump(exclude_unset=True))
        merged["kind"] = existing.kind
        merged.pop("id", None)
        saved = await alert_store.upsert_rule(merged)
        return self._to_rule_response(saved)

    async def delete_rule(self, rule_id: str) -> bool:
        return await alert_store.delete_rule(rule_id)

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
    ) -> AlertListResponse:
        await self.ensure_default_rules()
        data = await alert_store.list_alerts(
            status=status,
            severity=severity,
            kind=kind,
            query=query,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=page,
            page_size=page_size,
        )
        return AlertListResponse(
            total=int(data["total"]),
            page=page,
            page_size=page_size,
            items=[self._to_alert_response(item) for item in data["items"]],
        )

    async def get_alert(self, alert_id: str) -> AlertResponse:
        alert = await alert_store.get_alert(alert_id)
        if alert is None:
            raise not_found("Alert not found", code="alert_not_found")
        return self._to_alert_response(alert)

    async def get_alert_history(self, alert_id: str) -> list[AlertHistoryResponse]:
        alert = await alert_store.get_alert(alert_id)
        if alert is None:
            raise not_found("Alert not found", code="alert_not_found")
        history = await alert_store.list_history(alert_id)
        return [
            AlertHistoryResponse(
                id=item.id,
                alert_id=item.alert_id,
                event_type=item.event_type,
                actor=item.actor,
                message=item.message,
                metadata=item.metadata,
                created_at=item.created_at,
            )
            for item in history
        ]

    async def stats(self) -> AlertStatsResponse:
        await self.ensure_default_rules()
        data = await alert_store.stats()
        return AlertStatsResponse(**data)

    async def acknowledge_alert(self, alert_id: str, actor_email: str, payload: AlertAcknowledgeRequest) -> AlertResponse:
        alert = await alert_store.get_alert(alert_id)
        if alert is None:
            raise not_found("Alert not found", code="alert_not_found")
        if alert.status == "resolved":
            raise bad_request("Resolved alert cannot be acknowledged", code="alert_already_resolved")

        now = datetime.now(timezone.utc)
        updated = await alert_store.update_alert(
            alert_id,
            {
                "status": "acknowledged",
                "acknowledged_at": now,
                "acknowledged_by": actor_email,
                "last_seen_at": now,
            },
        )
        if updated is None:
            raise not_found("Alert not found", code="alert_not_found")

        await alert_store.add_history(
            {
                "alert_id": alert_id,
                "event_type": "acknowledged",
                "actor": actor_email,
                "message": payload.note or "Alert acknowledged",
                "metadata": {},
            }
        )
        return self._to_alert_response(updated)

    async def resolve_alert(self, alert_id: str, actor_email: str, payload: AlertResolveRequest) -> AlertResponse:
        alert = await alert_store.get_alert(alert_id)
        if alert is None:
            raise not_found("Alert not found", code="alert_not_found")
        if alert.status == "resolved":
            return self._to_alert_response(alert)

        now = datetime.now(timezone.utc)
        updated = await alert_store.update_alert(
            alert_id,
            {
                "status": "resolved",
                "resolved_at": now,
                "resolved_by": actor_email,
                "last_seen_at": now,
            },
        )
        if updated is None:
            raise not_found("Alert not found", code="alert_not_found")

        await alert_store.add_history(
            {
                "alert_id": alert_id,
                "event_type": "resolved",
                "actor": actor_email,
                "message": payload.note or "Alert resolved",
                "metadata": {},
            }
        )
        await alert_notification_service.notify_resolved(updated)
        return self._to_alert_response(updated)

    async def process_monitoring_result(
        self,
        *,
        application_id: str,
        resource_id: str,
        result: MonitoringCheckResult,
    ) -> None:
        await self.ensure_default_rules()
        kinds = self._candidate_kinds(result)
        for kind in kinds:
            rule = await alert_store.get_rule_by_kind(kind)
            if rule is None or not rule.enabled:
                continue
            breached, detail = await self._is_breached(rule, application_id=application_id, result=result)
            active = await alert_store.find_active_alert(application_id=application_id, kind=kind)

            if breached:
                if active is None:
                    title, message = self._render_title_message(kind=kind, result=result, detail=detail)
                    created = await alert_store.create_alert(
                        {
                            "rule_id": rule.id,
                            "kind": kind,
                            "severity": rule.severity,
                            "status": "active",
                            "title": title,
                            "message": message,
                            "application_id": application_id,
                            "resource_id": resource_id,
                            "details": detail,
                        }
                    )
                    await alert_store.add_history(
                        {
                            "alert_id": created.id,
                            "event_type": "created",
                            "actor": "system",
                            "message": "Alert created by threshold evaluator",
                            "metadata": detail,
                        }
                    )
                    delivery = await alert_notification_service.notify_opened(created)
                    await alert_store.add_history(
                        {
                            "alert_id": created.id,
                            "event_type": "notified",
                            "actor": "system",
                            "message": "Notification dispatch attempted",
                            "metadata": delivery,
                        }
                    )
                else:
                    updated = await alert_store.update_alert(
                        active.id,
                        {
                            "status": "active",
                            "message": self._render_title_message(kind=kind, result=result, detail=detail)[1],
                            "details": detail,
                            "last_seen_at": datetime.now(timezone.utc),
                        },
                    )
                    if updated is not None:
                        await alert_store.add_history(
                            {
                                "alert_id": updated.id,
                                "event_type": "updated",
                                "actor": "system",
                                "message": "Alert updated by threshold evaluator",
                                "metadata": detail,
                            }
                        )
            else:
                if active is not None:
                    now = datetime.now(timezone.utc)
                    resolved = await alert_store.update_alert(
                        active.id,
                        {
                            "status": "resolved",
                            "resolved_at": now,
                            "resolved_by": "system",
                            "last_seen_at": now,
                        },
                    )
                    if resolved is not None:
                        await alert_store.add_history(
                            {
                                "alert_id": resolved.id,
                                "event_type": "resolved",
                                "actor": "system",
                                "message": "Alert auto-resolved after recovery",
                                "metadata": detail,
                            }
                        )
                        await alert_notification_service.notify_resolved(resolved)

    @staticmethod
    def _candidate_kinds(result: MonitoringCheckResult) -> list[AlertKind]:
        if result.check_type == "ping":
            return ["ping_failure"]
        if result.check_type == "ssl":
            return ["certificate_expiry"]
        if result.check_type == "sql":
            return ["sql_down"]
        if result.check_type == "kubernetes":
            return ["node_down", "pod_crashloopbackoff", "cpu_high", "memory_high"]
        return []

    async def _is_breached(
        self,
        rule: AlertRuleDocument,
        *,
        application_id: str,
        result: MonitoringCheckResult,
    ) -> tuple[bool, dict[str, Any]]:
        if rule.kind in {"ping_failure", "sql_down"}:
            breaches = await self._check_consecutive_failures(
                application_id=application_id,
                check_type="ping" if rule.kind == "ping_failure" else "sql",
                required=rule.consecutive_failures,
            )
            return breaches, {"status": result.status, "message": result.message}

        if rule.kind == "certificate_expiry":
            expires_at_raw = result.details.get("expires_at") if isinstance(result.details, dict) else None
            if result.status == "unhealthy":
                return True, {"reason": "certificate_unhealthy", "expires_at": expires_at_raw}
            if not isinstance(expires_at_raw, str):
                return False, {"reason": "missing_expiry"}
            try:
                expires_at = datetime.fromisoformat(expires_at_raw)
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=timezone.utc)
            except ValueError:
                return False, {"reason": "invalid_expiry", "expires_at": expires_at_raw}
            days_left = (expires_at - datetime.now(timezone.utc)).total_seconds() / 86400
            threshold = float(rule.threshold_value if rule.threshold_value is not None else 30)
            breached = self._compare(days_left, threshold, rule.comparator)
            return breached, {"days_left": round(days_left, 2), "threshold_days": threshold, "expires_at": expires_at.isoformat()}

        if rule.kind == "node_down":
            nodes_down = int(result.details.get("nodes_down", 0)) if isinstance(result.details, dict) else 0
            breached = result.status == "unhealthy" or nodes_down > 0
            return breached, {"nodes_down": nodes_down, "status": result.status}

        if rule.kind == "pod_crashloopbackoff":
            crash_count = int(result.details.get("pods_crashloopbackoff", 0)) if isinstance(result.details, dict) else 0
            return crash_count > 0, {"pods_crashloopbackoff": crash_count}

        if rule.kind == "cpu_high":
            cpu = result.details.get("node_cpu_percent") if isinstance(result.details, dict) else None
            if cpu is None:
                return False, {"reason": "cpu_metric_missing"}
            threshold = float(rule.threshold_value if rule.threshold_value is not None else 85)
            breached = self._compare(float(cpu), threshold, rule.comparator)
            return breached, {"node_cpu_percent": float(cpu), "threshold": threshold}

        if rule.kind == "memory_high":
            mem = result.details.get("node_memory_percent") if isinstance(result.details, dict) else None
            if mem is None:
                return False, {"reason": "memory_metric_missing"}
            threshold = float(rule.threshold_value if rule.threshold_value is not None else 90)
            breached = self._compare(float(mem), threshold, rule.comparator)
            return breached, {"node_memory_percent": float(mem), "threshold": threshold}

        return False, {"reason": "unsupported_kind"}

    async def _check_consecutive_failures(self, *, application_id: str, check_type: str, required: int) -> bool:
        metrics = await monitoring_store.list_metrics_for_application(
            application_id=application_id,
            check_type=check_type,
            limit=max(required, 1),
        )
        if len(metrics) < required:
            return False
        sample = metrics[:required]
        return all(item.status == "unhealthy" for item in sample)

    @staticmethod
    def _compare(value: float, threshold: float, comparator: str) -> bool:
        if comparator == "gt":
            return value > threshold
        if comparator == "gte":
            return value >= threshold
        if comparator == "lt":
            return value < threshold
        if comparator == "lte":
            return value <= threshold
        if comparator == "eq":
            return value == threshold
        if comparator == "neq":
            return value != threshold
        return False

    @staticmethod
    def _render_title_message(kind: AlertKind, result: MonitoringCheckResult, detail: dict[str, Any]) -> tuple[str, str]:
        title_map = {
            "ping_failure": "Ping Failure",
            "cpu_high": "CPU High",
            "memory_high": "Memory High",
            "node_down": "Node Down",
            "pod_crashloopbackoff": "Pod CrashLoopBackOff",
            "certificate_expiry": "Certificate Expiry",
            "sql_down": "SQL Down",
        }
        title = title_map[kind]
        if kind == "cpu_high":
            return title, f"Node CPU is high: {detail.get('node_cpu_percent')}%"
        if kind == "memory_high":
            return title, f"Node memory is high: {detail.get('node_memory_percent')}%"
        if kind == "certificate_expiry":
            return title, f"Certificate expires in {detail.get('days_left')} days"
        if kind == "node_down":
            return title, "Kubernetes node is not ready"
        if kind == "pod_crashloopbackoff":
            return title, f"CrashLoopBackOff pods detected: {detail.get('pods_crashloopbackoff')}"
        return title, result.message

    @staticmethod
    def _to_rule_response(document: AlertRuleDocument) -> AlertRuleResponse:
        return AlertRuleResponse(
            id=document.id,
            kind=document.kind,
            name=document.name,
            description=document.description,
            enabled=document.enabled,
            severity=document.severity,
            threshold_value=document.threshold_value,
            comparator=document.comparator,
            consecutive_failures=document.consecutive_failures,
            created_at=document.created_at,
            updated_at=document.updated_at,
        )

    @staticmethod
    def _to_alert_response(document: AlertDocument) -> AlertResponse:
        return AlertResponse(
            id=document.id,
            rule_id=document.rule_id,
            kind=document.kind,
            severity=document.severity,
            status=document.status,
            title=document.title,
            message=document.message,
            application_id=document.application_id,
            resource_id=document.resource_id,
            details=document.details,
            first_seen_at=document.first_seen_at,
            last_seen_at=document.last_seen_at,
            acknowledged_at=document.acknowledged_at,
            acknowledged_by=document.acknowledged_by,
            resolved_at=document.resolved_at,
            resolved_by=document.resolved_by,
        )


alert_engine_service = AlertEngineService()
