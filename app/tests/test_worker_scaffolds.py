from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from unittest.mock import patch

from app.workers.kubernetes_worker import run_once as run_kubernetes_worker_once
from app.workers.logs_worker import run_once as run_logs_worker_once
from app.workers.ping_worker import run_once as run_ping_worker_once
from app.workers.sql_worker import run_once as run_sql_worker_once
from app.workers.ssl_worker import run_once as run_ssl_worker_once


def _sample_apps() -> list[SimpleNamespace]:
    return [
        SimpleNamespace(
            id="app-1",
            resource_id="resource-1",
            ping_enabled=True,
            ssl_enabled=False,
            kubernetes_enabled=True,
            sql_enabled=False,
            logs_enabled=True,
        ),
        SimpleNamespace(
            id="app-2",
            resource_id="resource-2",
            ping_enabled=False,
            ssl_enabled=True,
            kubernetes_enabled=False,
            sql_enabled=True,
            logs_enabled=False,
        ),
    ]


def test_ping_worker_reads_only_and_filters_ping_enabled() -> None:
    with patch(
        "app.workers.ping_worker.application_store.list_applications",
        new=AsyncMock(return_value=_sample_apps()),
    ), patch(
        "app.workers.ping_worker.run_ping_check",
        new=AsyncMock(return_value=SimpleNamespace(check_type="ping", status="healthy", latency_ms=1.0, message="ok", details={})),
    ), patch(
        "app.workers.ping_worker.monitoring_store.record_result",
        new=AsyncMock(return_value=None),
    ):
        result = asyncio.run(run_ping_worker_once())
    assert result == {"total_applications": 2, "eligible_applications": 1}


def test_ssl_worker_reads_only_and_filters_ssl_enabled() -> None:
    with patch(
        "app.workers.ssl_worker.application_store.list_applications",
        new=AsyncMock(return_value=_sample_apps()),
    ), patch(
        "app.workers.ssl_worker.run_ssl_check",
        new=AsyncMock(return_value=SimpleNamespace(check_type="ssl", status="healthy", latency_ms=1.0, message="ok", details={})),
    ), patch(
        "app.workers.ssl_worker.monitoring_store.record_result",
        new=AsyncMock(return_value=None),
    ):
        result = asyncio.run(run_ssl_worker_once())
    assert result == {"total_applications": 2, "eligible_applications": 1}


def test_kubernetes_worker_reads_only_and_filters_kubernetes_enabled() -> None:
    with patch(
        "app.workers.kubernetes_worker.application_store.list_applications",
        new=AsyncMock(return_value=_sample_apps()),
    ), patch(
        "app.workers.kubernetes_worker.run_kubernetes_check",
        new=AsyncMock(return_value=SimpleNamespace(check_type="kubernetes", status="healthy", latency_ms=1.0, message="ok", details={})),
    ), patch(
        "app.workers.kubernetes_worker.monitoring_store.record_result",
        new=AsyncMock(return_value=None),
    ):
        result = asyncio.run(run_kubernetes_worker_once())
    assert result == {"total_applications": 2, "eligible_applications": 1}


def test_sql_worker_reads_only_and_filters_sql_enabled() -> None:
    with patch(
        "app.workers.sql_worker.application_store.list_applications",
        new=AsyncMock(return_value=_sample_apps()),
    ), patch(
        "app.workers.sql_worker.run_sql_check",
        new=AsyncMock(return_value=SimpleNamespace(check_type="sql", status="healthy", latency_ms=1.0, message="ok", details={})),
    ), patch(
        "app.workers.sql_worker.monitoring_store.record_result",
        new=AsyncMock(return_value=None),
    ):
        result = asyncio.run(run_sql_worker_once())
    assert result == {"total_applications": 2, "eligible_applications": 1}


def test_logs_worker_reads_only_and_filters_logs_enabled() -> None:
    with patch(
        "app.workers.logs_worker.application_store.list_applications",
        new=AsyncMock(return_value=_sample_apps()),
    ), patch(
        "app.workers.logs_worker.run_logs_check",
        new=AsyncMock(return_value=SimpleNamespace(check_type="logs", status="healthy", latency_ms=1.0, message="ok", details={})),
    ), patch(
        "app.workers.logs_worker.monitoring_store.record_result",
        new=AsyncMock(return_value=None),
    ):
        result = asyncio.run(run_logs_worker_once())
    assert result == {"total_applications": 2, "eligible_applications": 1}
