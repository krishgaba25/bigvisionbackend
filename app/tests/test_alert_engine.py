from __future__ import annotations

import asyncio

from app.schemas.monitoring import MonitoringCheckResult
from app.services.alert_engine_service import alert_engine_service
from app.services.alert_store import alert_store
from app.services.monitoring_store import monitoring_store


def test_ping_alert_lifecycle_from_monitoring_results() -> None:
    app_id = "alert-app-ping"
    resource_id = "resource-ping"

    first_failure = MonitoringCheckResult(
        check_type="ping",
        status="unhealthy",
        latency_ms=100.0,
        message="Ping check failed",
        details={"status_code": 503},
    )
    second_failure = MonitoringCheckResult(
        check_type="ping",
        status="unhealthy",
        latency_ms=90.0,
        message="Ping check failed",
        details={"status_code": 503},
    )
    recovery = MonitoringCheckResult(
        check_type="ping",
        status="healthy",
        latency_ms=15.0,
        message="HTTP 200",
        details={"status_code": 200},
    )

    asyncio.run(alert_engine_service.ensure_default_rules())

    asyncio.run(monitoring_store.record_result(application_id=app_id, resource_id=resource_id, result=first_failure))
    initial = asyncio.run(
        alert_engine_service.list_alerts(
            status="all",
            severity="all",
            kind="ping_failure",
            query="",
            sort_by="last_seen_at",
            sort_dir="desc",
            page=1,
            page_size=20,
        )
    )
    assert initial.total == 0

    asyncio.run(monitoring_store.record_result(application_id=app_id, resource_id=resource_id, result=second_failure))
    active = asyncio.run(
        alert_engine_service.list_alerts(
            status="active",
            severity="all",
            kind="ping_failure",
            query="",
            sort_by="last_seen_at",
            sort_dir="desc",
            page=1,
            page_size=20,
        )
    )
    assert active.total >= 1
    alert_id = active.items[0].id

    history = asyncio.run(alert_store.list_history(alert_id))
    assert history

    asyncio.run(monitoring_store.record_result(application_id=app_id, resource_id=resource_id, result=recovery))
    resolved = asyncio.run(alert_engine_service.get_alert(alert_id))
    assert resolved.status == "resolved"
