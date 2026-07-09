from __future__ import annotations

import asyncio
import socket
import ssl
import sqlite3
import time
from datetime import datetime
from urllib.parse import urlparse

import httpx

from app.schemas.applications import ApplicationDocument
from app.schemas.monitoring import MonitoringCheckResult


def _extract_host_port(value: str, default_port: int) -> tuple[str, int] | None:
    parsed = urlparse(value)
    if parsed.hostname:
        return parsed.hostname, parsed.port or default_port
    if ":" in value and "/" not in value:
        host, _, port_raw = value.partition(":")
        if host and port_raw.isdigit():
            return host, int(port_raw)
    return None


async def run_ping_check(application: ApplicationDocument) -> MonitoringCheckResult:
    if not application.url:
        return MonitoringCheckResult(
            check_type="ping",
            status="unhealthy",
            message="Missing URL for ping check",
            details={"reason": "missing_url"},
        )

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            response = await client.get(application.url)
        latency_ms = (time.perf_counter() - start) * 1000.0
        status_value = "healthy" if response.status_code < 500 else "unhealthy"
        return MonitoringCheckResult(
            check_type="ping",
            status=status_value,
            latency_ms=latency_ms,
            message=f"HTTP {response.status_code}",
            details={"status_code": response.status_code},
        )
    except Exception as exc:
        latency_ms = (time.perf_counter() - start) * 1000.0
        return MonitoringCheckResult(
            check_type="ping",
            status="unhealthy",
            latency_ms=latency_ms,
            message="Ping check failed",
            details={"error": str(exc)},
        )


def _read_ssl_cert(host: str, port: int) -> dict[str, str]:
    context = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=8.0) as raw_socket:
        with context.wrap_socket(raw_socket, server_hostname=host) as wrapped:
            cert = wrapped.getpeercert()
    return cert


async def run_ssl_check(application: ApplicationDocument) -> MonitoringCheckResult:
    if not application.url:
        return MonitoringCheckResult(
            check_type="ssl",
            status="unhealthy",
            message="Missing URL for SSL check",
            details={"reason": "missing_url"},
        )

    parsed = urlparse(application.url)
    if parsed.scheme != "https" or not parsed.hostname:
        return MonitoringCheckResult(
            check_type="ssl",
            status="unhealthy",
            message="SSL check requires HTTPS URL",
            details={"reason": "invalid_https_target"},
        )

    host = parsed.hostname
    port = parsed.port or 443
    start = time.perf_counter()
    try:
        cert = await asyncio.to_thread(_read_ssl_cert, host, port)
        latency_ms = (time.perf_counter() - start) * 1000.0
        not_after = cert.get("notAfter")
        expires_at = None
        if isinstance(not_after, str):
            expires_at = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")

        if expires_at and expires_at <= datetime.utcnow():
            return MonitoringCheckResult(
                check_type="ssl",
                status="unhealthy",
                latency_ms=latency_ms,
                message="Certificate expired",
                details={"expires_at": expires_at.isoformat()},
            )

        return MonitoringCheckResult(
            check_type="ssl",
            status="healthy",
            latency_ms=latency_ms,
            message="Certificate valid",
            details={"expires_at": expires_at.isoformat() if expires_at else None},
        )
    except Exception as exc:
        latency_ms = (time.perf_counter() - start) * 1000.0
        return MonitoringCheckResult(
            check_type="ssl",
            status="unhealthy",
            latency_ms=latency_ms,
            message="SSL check failed",
            details={"error": str(exc)},
        )


async def _http_health(url: str) -> tuple[int, float]:
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        response = await client.get(url)
    return response.status_code, (time.perf_counter() - start) * 1000.0


def _extract_kubernetes_signals(payload: dict) -> dict:
    cpu = payload.get("node_cpu_percent")
    memory = payload.get("node_memory_percent")

    nodes_down = 0
    nodes = payload.get("nodes")
    if isinstance(nodes, list):
        for node in nodes:
            if isinstance(node, dict) and node.get("ready") is False:
                nodes_down += 1

    crash_loop = 0
    pods = payload.get("pods")
    if isinstance(pods, list):
        for pod in pods:
            if not isinstance(pod, dict):
                continue
            reason = str(pod.get("reason", "")).lower()
            phase = str(pod.get("phase", "")).lower()
            if "crashloopbackoff" in reason or "crashloopbackoff" in phase:
                crash_loop += 1

    signals = {
        "node_cpu_percent": float(cpu) if isinstance(cpu, (int, float)) else None,
        "node_memory_percent": float(memory) if isinstance(memory, (int, float)) else None,
        "nodes_down": nodes_down,
        "pods_crashloopbackoff": crash_loop,
    }
    return signals


async def run_kubernetes_check(application: ApplicationDocument) -> MonitoringCheckResult:
    if application.url:
        target = application.url.rstrip("/") + "/healthz"
        try:
            start = time.perf_counter()
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                response = await client.get(target)
            latency_ms = (time.perf_counter() - start) * 1000.0

            details: dict = {"target": target, "status_code": response.status_code}
            try:
                body = response.json()
                if isinstance(body, dict):
                    details.update(_extract_kubernetes_signals(body))
            except Exception:
                pass

            status_code = response.status_code
            return MonitoringCheckResult(
                check_type="kubernetes",
                status="healthy" if status_code < 500 else "unhealthy",
                latency_ms=latency_ms,
                message=f"Kubernetes health endpoint HTTP {status_code}",
                details=details,
            )
        except Exception as exc:
            return MonitoringCheckResult(
                check_type="kubernetes",
                status="unhealthy",
                message="Kubernetes health check failed",
                details={"target": target, "error": str(exc)},
            )

    if application.cluster_name:
        host = application.cluster_name
        start = time.perf_counter()
        try:
            await asyncio.to_thread(socket.create_connection, (host, 443), 8.0)
            latency_ms = (time.perf_counter() - start) * 1000.0
            return MonitoringCheckResult(
                check_type="kubernetes",
                status="healthy",
                latency_ms=latency_ms,
                message="Kubernetes API endpoint reachable",
                details={"host": host, "port": 443},
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            return MonitoringCheckResult(
                check_type="kubernetes",
                status="unhealthy",
                latency_ms=latency_ms,
                message="Kubernetes API reachability failed",
                details={"host": host, "port": 443, "error": str(exc)},
            )

    return MonitoringCheckResult(
        check_type="kubernetes",
        status="unhealthy",
        message="Missing Kubernetes target configuration",
        details={"reason": "missing_target"},
    )


def _sqlite_health(database_url: str) -> None:
    path = database_url.replace("sqlite:///", "", 1)
    conn = sqlite3.connect(path, timeout=5.0)
    try:
        conn.execute("SELECT 1")
    finally:
        conn.close()


async def run_sql_check(application: ApplicationDocument) -> MonitoringCheckResult:
    if not application.database:
        return MonitoringCheckResult(
            check_type="sql",
            status="unhealthy",
            message="Missing database target",
            details={"reason": "missing_database"},
        )

    target = application.database
    start = time.perf_counter()

    try:
        if target.startswith("sqlite:///"):
            await asyncio.to_thread(_sqlite_health, target)
            latency_ms = (time.perf_counter() - start) * 1000.0
            return MonitoringCheckResult(
                check_type="sql",
                status="healthy",
                latency_ms=latency_ms,
                message="SQLite query succeeded",
                details={"target": "sqlite"},
            )

        parsed = urlparse(target)
        default_port = {
            "postgres": 5432,
            "postgresql": 5432,
            "mysql": 3306,
            "mssql": 1433,
            "sqlserver": 1433,
        }.get(parsed.scheme, 5432)
        extracted = _extract_host_port(target, default_port)
        if extracted is None:
            return MonitoringCheckResult(
                check_type="sql",
                status="unhealthy",
                message="Invalid SQL target format",
                details={"reason": "invalid_target"},
            )

        host, port = extracted
        await asyncio.to_thread(socket.create_connection, (host, port), 8.0)
        latency_ms = (time.perf_counter() - start) * 1000.0
        return MonitoringCheckResult(
            check_type="sql",
            status="healthy",
            latency_ms=latency_ms,
            message="SQL endpoint reachable",
            details={"host": host, "port": port},
        )
    except Exception as exc:
        latency_ms = (time.perf_counter() - start) * 1000.0
        return MonitoringCheckResult(
            check_type="sql",
            status="unhealthy",
            latency_ms=latency_ms,
            message="SQL check failed",
            details={"target": target, "error": str(exc)},
        )


async def run_logs_check(application: ApplicationDocument) -> MonitoringCheckResult:
    if application.url:
        target = application.url.rstrip("/") + "/logs/health"
        try:
            status_code, latency_ms = await _http_health(target)
            return MonitoringCheckResult(
                check_type="logs",
                status="healthy" if status_code < 500 else "unhealthy",
                latency_ms=latency_ms,
                message=f"Logs endpoint HTTP {status_code}",
                details={"target": target, "status_code": status_code},
            )
        except Exception as exc:
            return MonitoringCheckResult(
                check_type="logs",
                status="unhealthy",
                message="Logs endpoint check failed",
                details={"target": target, "error": str(exc)},
            )

    if application.cluster_name:
        host = application.cluster_name
        start = time.perf_counter()
        try:
            await asyncio.to_thread(socket.create_connection, (host, 443), 8.0)
            latency_ms = (time.perf_counter() - start) * 1000.0
            return MonitoringCheckResult(
                check_type="logs",
                status="healthy",
                latency_ms=latency_ms,
                message="Logs sink endpoint reachable",
                details={"host": host, "port": 443},
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            return MonitoringCheckResult(
                check_type="logs",
                status="unhealthy",
                latency_ms=latency_ms,
                message="Logs sink check failed",
                details={"host": host, "port": 443, "error": str(exc)},
            )

    return MonitoringCheckResult(
        check_type="logs",
        status="unhealthy",
        message="Missing logs target configuration",
        details={"reason": "missing_target"},
    )
