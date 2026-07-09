from __future__ import annotations

import asyncio

from app.schemas.monitoring import MonitoringCheckResult
from app.services.monitoring_store import monitoring_store


def test_monitoring_store_records_state_and_history() -> None:
    app_id = "app-monitor-1"
    resource_id = "resource-monitor-1"

    result = MonitoringCheckResult(
        check_type="ping",
        status="healthy",
        latency_ms=25.5,
        message="HTTP 200",
        details={"status_code": 200},
    )
    asyncio.run(
        monitoring_store.record_result(
            application_id=app_id,
            resource_id=resource_id,
            result=result,
        )
    )

    states = asyncio.run(monitoring_store.list_latest_states())
    state = next(
        item
        for item in states
        if item.application_id == app_id and item.check_type == "ping"
    )
    assert state.status == "healthy"
    assert state.latency_ms == 25.5

    metrics = asyncio.run(
        monitoring_store.list_metrics_for_application(
            application_id=app_id,
            check_type="ping",
            limit=20,
        )
    )
    assert metrics
    assert metrics[0].status == "healthy"
    assert metrics[0].resource_id == resource_id
