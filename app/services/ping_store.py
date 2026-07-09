from __future__ import annotations

import csv
import io
import json
import threading
import time
from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import settings
from app.services.mailer import mailer

try:
    import redis
except ImportError:  # pragma: no cover - dependency handled at runtime
    redis = None

INITIAL_PROBES = [
    {
        "id": "p1",
        "name": "IPVault PV API",
        "target": "https://ipvault.example/api/health",
        "env": "prod",
        "interval_sec": 60,
        "expected_status": 200,
        "failures_before_alert": 2,
        "timeout_ms": 8000,
        "app_group": "IP Vault",
        "probe_type": "Public",
        "latency_threshold_ms": None,
        "environment_label": "prod",
        "hosting_cloud": "Azure",
        "last_result": "pending",
        "status": "unknown",
        "latency_ms": 0,
        "maintenance": False,
        "consecutive_failures": 0,
        "last_checked_at": None,
        "last_status_change_at": None,
        "latest_error_type": None,
        "latest_error_detail": None,
        "latest_http_status": None,
        "active_alert_id": None,
    }
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return utc_now().isoformat()


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def human_age(iso_value: str) -> str:
    created_at = parse_iso(iso_value)
    if created_at is None:
        return "n/a"
    delta = utc_now() - created_at
    seconds = int(delta.total_seconds())
    if seconds < 60:
        return f"{seconds}s ago"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    return f"{days}d ago"


def classify_error(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, httpx.ConnectTimeout):
        return "connect_timeout", str(exc)
    if isinstance(exc, httpx.ReadTimeout):
        return "read_timeout", str(exc)
    if isinstance(exc, httpx.ConnectError):
        detail = str(exc)
        lowered = detail.lower()
        if "certificate" in lowered or "ssl" in lowered or "tls" in lowered:
            return "tls_error", detail
        if "name or service not known" in lowered or "nodename" in lowered or "dns" in lowered or "getaddrinfo" in lowered:
            return "dns_error", detail
        return "connection_error", detail
    if isinstance(exc, httpx.TimeoutException):
        return "timeout", str(exc)
    if isinstance(exc, httpx.HTTPError):
        return "http_error", str(exc)
    return "unknown_error", str(exc)


class PingStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: list[dict[str, Any]] = []
        self._alerts: list[dict[str, Any]] = []
        self._history: list[dict[str, Any]] = []
        self._next_id = 1
        self._next_alert_id = 1
        self._redis = self._build_redis_client()
        self._load_state()

    def _build_redis_client(self) -> redis.Redis | None:
        if not settings.redis_enabled or redis is None:
            return None
        try:
            client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
            client.ping()
            return client
        except Exception:
            return None

    def _state_payload(self) -> dict[str, Any]:
        return {
            "items": self._items,
            "alerts": self._alerts,
            "next_id": self._next_id,
            "next_alert_id": self._next_alert_id,
        }

    def _save_state_locked(self) -> None:
        if self._redis is None:
            return
        try:
            self._redis.set(settings.redis_state_key, json.dumps(self._state_payload()))
        except Exception:
            pass

    def _append_history_locked(self, event: dict[str, Any]) -> None:
        self._history.append(event)
        max_size = max(1000, int(settings.redis_history_max))
        if len(self._history) > max_size:
            self._history = self._history[-max_size:]

        if self._redis is None:
            return
        try:
            self._redis.lpush(settings.redis_history_key, json.dumps(event))
            self._redis.ltrim(settings.redis_history_key, 0, max_size - 1)
        except Exception:
            pass

    def _seed_default_state(self) -> None:
        self._items = deepcopy(INITIAL_PROBES)
        self._alerts = []
        self._history = []
        self._next_id = 2
        self._next_alert_id = 1

    def _load_state(self) -> None:
        if self._redis is None:
            self._seed_default_state()
            return

        try:
            raw_state = self._redis.get(settings.redis_state_key)
            if raw_state:
                payload = json.loads(raw_state)
                self._items = payload.get("items", [])
                self._alerts = payload.get("alerts", [])
                self._next_id = int(payload.get("next_id", 1))
                self._next_alert_id = int(payload.get("next_alert_id", 1))
            else:
                self._seed_default_state()
                self._save_state_locked()

            raw_history = self._redis.lrange(settings.redis_history_key, 0, max(0, int(settings.redis_history_max) - 1))
            history: list[dict[str, Any]] = []
            for raw in reversed(raw_history):
                try:
                    history.append(json.loads(raw))
                except Exception:
                    continue
            self._history = history
        except Exception:
            self._seed_default_state()

    def _next_probe_key_locked(self) -> str:
        key = f"p{self._next_id}"
        self._next_id += 1
        return key

    def _next_alert_key_locked(self) -> str:
        key = f"a{self._next_alert_id}"
        self._next_alert_id += 1
        return key

    def _build_probe(self, probe_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": probe_id,
            "name": payload["name"],
            "target": payload["target"],
            "env": payload.get("env", "prod"),
            "interval_sec": max(5, int(payload.get("interval_sec", 60))),
            "expected_status": int(payload.get("expected_status", 200)),
            "failures_before_alert": max(1, int(payload.get("failures_before_alert", 2))),
            "timeout_ms": max(1000, int(payload.get("timeout_ms", 8000))),
            "app_group": payload.get("app_group", "Unassigned"),
            "probe_type": payload.get("probe_type", "Public"),
            "latency_threshold_ms": payload.get("latency_threshold_ms"),
            "environment_label": payload.get("environment_label", payload.get("env", "prod")),
            "hosting_cloud": payload.get("hosting_cloud", "Unknown"),
            "last_result": "pending",
            "status": "unknown",
            "latency_ms": 0,
            "maintenance": bool(payload.get("maintenance", False)),
            "consecutive_failures": 0,
            "last_checked_at": None,
            "last_status_change_at": None,
            "latest_error_type": None,
            "latest_error_detail": None,
            "latest_http_status": None,
            "active_alert_id": None,
        }

    def list(self, env: str, status: str, query: str, sort_by: str, sort_dir: str, page: int, page_size: int) -> dict:
        with self._lock:
            rows = [
                item
                for item in self._items
                if (env == "all" or item["env"] == env)
                and (status == "all" or item["status"] == status)
                and (query.lower() in item["name"].lower() or query.lower() in item["target"].lower())
            ]

            if sort_by not in {"name", "env", "status", "latency_ms", "interval_sec", "consecutive_failures"}:
                sort_by = "name"
            reverse = sort_dir == "desc"
            rows.sort(key=lambda item: item[sort_by], reverse=reverse)

            filtered_total = len(rows)
            safe_page = max(page, 1)
            safe_page_size = max(page_size, 1)
            start = (safe_page - 1) * safe_page_size
            end = start + safe_page_size
            paged_rows = rows[start:end]

            counts = Counter(item["status"] for item in self._items)
            unstable = counts.get("unknown", 0)
            return {
                "unstable": unstable,
                "degraded": counts.get("degraded", 0),
                "up": counts.get("healthy", 0),
                "total": len(self._items),
                "filtered_total": filtered_total,
                "page": safe_page,
                "page_size": safe_page_size,
                "sort_by": sort_by,
                "sort_dir": sort_dir,
                "items": deepcopy(paged_rows),
            }

    def list_all(self) -> list[dict]:
        with self._lock:
            return deepcopy(self._items)

    def ensure_probe(
        self,
        *,
        name: str,
        target: str,
        env: str,
        interval_sec: int,
        failures_before_alert: int,
        timeout_ms: int,
        app_group: str,
    ) -> dict:
        with self._lock:
            for item in self._items:
                if item["target"].lower() == target.lower():
                    item["name"] = name
                    item["env"] = env
                    item["interval_sec"] = max(5, int(interval_sec))
                    item["failures_before_alert"] = max(1, int(failures_before_alert))
                    item["timeout_ms"] = max(1000, int(timeout_ms))
                    item["app_group"] = app_group
                    self._save_state_locked()
                    return deepcopy(item)
            probe = self._build_probe(
                probe_id=self._next_probe_key_locked(),
                payload={
                    "name": name,
                    "target": target,
                    "env": env,
                    "interval_sec": interval_sec,
                    "failures_before_alert": failures_before_alert,
                    "timeout_ms": timeout_ms,
                    "app_group": app_group,
                },
            )
            self._items.append(probe)
            self._save_state_locked()
            return deepcopy(probe)

    def create(self, payload: dict) -> dict:
        with self._lock:
            probe = self._build_probe(probe_id=self._next_probe_key_locked(), payload=payload)
            self._items.append(probe)
            self._save_state_locked()
            return deepcopy(probe)

    def update(self, probe_id: str, payload: dict) -> dict | None:
        with self._lock:
            for item in self._items:
                if item["id"] != probe_id:
                    continue
                item["name"] = payload.get("name", item["name"])
                item["target"] = payload.get("target", item["target"])
                item["env"] = payload.get("env", item["env"])
                item["interval_sec"] = max(5, int(payload.get("interval_sec", item["interval_sec"])))
                item["expected_status"] = int(payload.get("expected_status", item["expected_status"]))
                item["failures_before_alert"] = max(1, int(payload.get("failures_before_alert", item["failures_before_alert"])))
                item["timeout_ms"] = max(1000, int(payload.get("timeout_ms", item["timeout_ms"])))
                item["app_group"] = payload.get("app_group", item["app_group"])
                item["probe_type"] = payload.get("probe_type", item["probe_type"])
                item["latency_threshold_ms"] = payload.get("latency_threshold_ms", item["latency_threshold_ms"])
                item["environment_label"] = payload.get("environment_label", item["environment_label"])
                item["hosting_cloud"] = payload.get("hosting_cloud", item["hosting_cloud"])
                self._save_state_locked()
                return deepcopy(item)
        return None

    def delete(self, probe_id: str) -> bool:
        with self._lock:
            start_len = len(self._items)
            self._items = [item for item in self._items if item["id"] != probe_id]
            changed = len(self._items) != start_len
            if changed:
                self._save_state_locked()
            return changed

    def toggle_maintenance(self, probe_id: str) -> dict | None:
        with self._lock:
            for item in self._items:
                if item["id"] != probe_id:
                    continue
                item["maintenance"] = not item["maintenance"]
                self._save_state_locked()
                return deepcopy(item)
        return None

    def export_csv(self) -> str:
        with self._lock:
            output = io.StringIO()
            writer = csv.DictWriter(
                output,
                fieldnames=[
                    "id",
                    "name",
                    "target",
                    "env",
                    "interval_sec",
                    "expected_status",
                    "failures_before_alert",
                    "timeout_ms",
                    "app_group",
                    "probe_type",
                    "latency_threshold_ms",
                    "environment_label",
                    "hosting_cloud",
                    "status",
                    "latency_ms",
                    "maintenance",
                ],
            )
            writer.writeheader()
            for row in self._items:
                writer.writerow(
                    {
                        "id": row["id"],
                        "name": row["name"],
                        "target": row["target"],
                        "env": row["env"],
                        "interval_sec": row["interval_sec"],
                        "expected_status": row["expected_status"],
                        "failures_before_alert": row["failures_before_alert"],
                        "timeout_ms": row["timeout_ms"],
                        "app_group": row["app_group"],
                        "probe_type": row["probe_type"],
                        "latency_threshold_ms": row["latency_threshold_ms"],
                        "environment_label": row["environment_label"],
                        "hosting_cloud": row["hosting_cloud"],
                        "status": row["status"],
                        "latency_ms": row["latency_ms"],
                        "maintenance": row["maintenance"],
                    }
                )
            return output.getvalue()

    def import_csv(self, csv_content: str) -> int:
        reader = csv.DictReader(io.StringIO(csv_content))
        created = 0
        with self._lock:
            for row in reader:
                if not row.get("name") or not row.get("target"):
                    continue
                probe = self._build_probe(
                    probe_id=self._next_probe_key_locked(),
                    payload={
                        "name": row["name"],
                        "target": row["target"],
                        "env": row.get("env", "prod") or "prod",
                        "interval_sec": int(row.get("interval_sec", 60) or 60),
                        "expected_status": int(row.get("expected_status", 200) or 200),
                        "failures_before_alert": int(row.get("failures_before_alert", 2) or 2),
                        "timeout_ms": int(row.get("timeout_ms", 8000) or 8000),
                        "app_group": row.get("app_group", "Unassigned") or "Unassigned",
                        "probe_type": row.get("probe_type", "Public") or "Public",
                        "latency_threshold_ms": int(row["latency_threshold_ms"]) if row.get("latency_threshold_ms") else None,
                        "environment_label": row.get("environment_label", row.get("env", "prod")) or "prod",
                        "hosting_cloud": row.get("hosting_cloud", "Unknown") or "Unknown",
                        "maintenance": str(row.get("maintenance", "False")).lower() == "true",
                    },
                )
                probe["last_result"] = "imported"
                probe["status"] = row.get("status", "unknown") or "unknown"
                probe["latency_ms"] = int(row.get("latency_ms", 0) or 0)
                self._items.append(probe)
                created += 1
            if created:
                self._save_state_locked()
        return created

    def _create_critical_alert_locked(self, probe: dict, error_type: str, error_detail: str) -> dict:
        alert = {
            "id": self._next_alert_key_locked(),
            "severity": "critical",
            "category": "Ping",
            "title": f"{probe['name']} is DOWN ({error_type})",
            "resource": probe["target"],
            "status": "active",
            "created_at": now_iso(),
            "resolved_at": None,
            "age": "0s ago",
            "details": {
                "probe_id": probe["id"],
                "app_group": probe.get("app_group", "Unassigned"),
                "error_type": error_type,
                "error_detail": error_detail,
                "latest_http_status": probe.get("latest_http_status"),
                "latest_latency_ms": probe.get("latency_ms"),
                "last_checked_at": probe.get("last_checked_at"),
                "where": probe["target"],
                "what": "endpoint_down",
                "why": error_detail,
            },
        }
        self._alerts.insert(0, alert)
        return alert

    def _resolve_alert_locked(self, alert_id: str, probe: dict) -> None:
        for alert in self._alerts:
            if alert["id"] != alert_id:
                continue
            alert["status"] = "history"
            alert["resolved_at"] = now_iso()
            alert["details"]["recovered_at"] = now_iso()
            alert["details"]["recovery_status"] = "healthy"
            alert["title"] = f"{probe['name']} recovered"
            return

    def run_probe_check(self, probe_id: str) -> dict | None:
        with self._lock:
            probe = next((item for item in self._items if item["id"] == probe_id), None)
            if probe is None:
                return None
            probe_snapshot = deepcopy(probe)

        if probe_snapshot.get("maintenance"):
            with self._lock:
                probe = next((item for item in self._items if item["id"] == probe_id), None)
                if probe is None:
                    return None
                probe["last_checked_at"] = now_iso()
                probe["last_result"] = "maintenance_window"
                self._save_state_locked()
                return deepcopy(probe)

        started = time.perf_counter()
        error_type: str | None = None
        error_detail: str | None = None
        http_status: int | None = None
        ok = False

        try:
            timeout_sec = max(1.0, float(probe_snapshot["timeout_ms"]) / 1000.0)
            with httpx.Client(timeout=timeout_sec, follow_redirects=True) as client:
                response = client.get(probe_snapshot["target"])
                http_status = response.status_code
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            ok = http_status == int(probe_snapshot["expected_status"])
            if ok:
                result_text = f"HTTP {http_status}"
            else:
                error_type = "http_error_status"
                error_detail = f"expected {probe_snapshot['expected_status']}, got {http_status}"
                result_text = error_detail
        except Exception as exc:  # pragma: no cover - network outcomes vary by runtime
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            error_type, error_detail = classify_error(exc)
            result_text = error_detail

        should_send_critical = False
        should_send_recovery = False
        critical_payload: dict[str, Any] = {}
        recovery_payload: dict[str, Any] = {}

        with self._lock:
            probe = next((item for item in self._items if item["id"] == probe_id), None)
            if probe is None:
                return None

            previous_status = probe["status"]
            checked_at = now_iso()
            probe["last_checked_at"] = checked_at
            probe["latency_ms"] = elapsed_ms
            probe["latest_http_status"] = http_status

            if ok:
                probe["status"] = "healthy"
                probe["last_result"] = result_text
                probe["consecutive_failures"] = 0
                probe["latest_error_type"] = None
                probe["latest_error_detail"] = None
                if previous_status != "healthy":
                    probe["last_status_change_at"] = checked_at

                active_alert_id = probe.get("active_alert_id")
                if active_alert_id:
                    self._resolve_alert_locked(active_alert_id, probe)
                    probe["active_alert_id"] = None
                    should_send_recovery = True
                    recovery_payload = {
                        "probe_name": probe["name"],
                        "target": probe["target"],
                        "recovered_at": checked_at,
                        "latency_ms": elapsed_ms,
                    }
            else:
                probe["status"] = "degraded"
                probe["last_result"] = result_text
                probe["consecutive_failures"] += 1
                probe["latest_error_type"] = error_type
                probe["latest_error_detail"] = error_detail
                if previous_status == "healthy":
                    probe["last_status_change_at"] = checked_at

                should_alert = probe["consecutive_failures"] >= int(probe["failures_before_alert"])
                if should_alert and not probe.get("active_alert_id"):
                    alert = self._create_critical_alert_locked(
                        probe=probe,
                        error_type=error_type or "probe_failure",
                        error_detail=error_detail or "unknown probe failure",
                    )
                    probe["active_alert_id"] = alert["id"]
                    should_send_critical = True
                    critical_payload = {
                        "probe_name": probe["name"],
                        "target": probe["target"],
                        "error_type": probe["latest_error_type"] or "probe_failure",
                        "error_detail": probe["latest_error_detail"] or "unknown failure",
                        "checked_at": checked_at,
                        "status_code": http_status,
                        "latency_ms": elapsed_ms,
                    }

            history_event = {
                "timestamp": checked_at,
                "probe_id": probe["id"],
                "probe_name": probe["name"],
                "target": probe["target"],
                "env": probe["env"],
                "app_group": probe.get("app_group", "Unassigned"),
                "status": probe["status"],
                "latency_ms": probe["latency_ms"],
                "http_status": probe.get("latest_http_status"),
                "error_type": probe.get("latest_error_type"),
            }
            self._append_history_locked(history_event)
            self._save_state_locked()
            result = deepcopy(probe)

        if should_send_critical:
            mailer.send_critical(**critical_payload)
        if should_send_recovery:
            mailer.send_recovery(**recovery_payload)

        return result

    def list_alerts(
        self,
        *,
        status: str,
        severity: str,
        category: str,
        query: str,
        sort_by: str,
        sort_dir: str,
        page: int,
        page_size: int,
    ) -> dict:
        with self._lock:
            rows: list[dict] = []
            for row in self._alerts:
                normalized = deepcopy(row)
                normalized["age"] = human_age(normalized.get("created_at", ""))
                rows.append(normalized)

            filtered = [
                row
                for row in rows
                if (status == "all" or row["status"] == status)
                and (severity == "all" or row["severity"] == severity)
                and (category == "all" or row["category"].lower() == category.lower())
                and (
                    query.lower() in row["title"].lower()
                    or query.lower() in row["resource"].lower()
                    or query.lower() in str(row.get("details", {})).lower()
                )
            ]

            if sort_by not in {"severity", "category", "title", "resource", "age"}:
                sort_by = "age"
            reverse = sort_dir == "desc"
            if sort_by == "age":
                filtered.sort(key=lambda item: item.get("created_at", ""), reverse=not reverse)
            else:
                filtered.sort(key=lambda item: item.get(sort_by, ""), reverse=reverse)

            filtered_total = len(filtered)
            start = (page - 1) * page_size
            end = start + page_size
            paged = filtered[start:end]

            return {
                "status": status,
                "severity": severity,
                "category": category,
                "query": query,
                "updated_at": now_iso(),
                "total": filtered_total,
                "page": page,
                "page_size": page_size,
                "sort_by": sort_by,
                "sort_dir": sort_dir,
                "items": paged,
            }

    def _history_for_probe_window(self, probe_id: str, seconds: int, env: str) -> list[dict]:
        cutoff = utc_now() - timedelta(seconds=seconds)
        rows = []
        for item in self._history:
            if item.get("probe_id") != probe_id:
                continue
            if env != "all" and item.get("env") != env:
                continue
            ts = parse_iso(item.get("timestamp"))
            if ts is None or ts < cutoff:
                continue
            rows.append(item)
        return rows

    def _group_availability(self, probes: list[dict], seconds: int, env: str) -> float:
        if not probes:
            return 100.0
        values: list[float] = []
        for probe in probes:
            history = self._history_for_probe_window(probe["id"], seconds, env)
            if history:
                up = sum(1 for event in history if event.get("status") == "healthy")
                values.append((up / len(history)) * 100)
            else:
                values.append(100.0 if probe.get("status") == "healthy" else 0.0)
        return round(sum(values) / len(values), 2)

    def _alerts_last_24h(self, probes: list[dict], env: str) -> int:
        probe_ids = {probe["id"] for probe in probes if env == "all" or probe.get("env") == env}
        cutoff = utc_now() - timedelta(hours=24)
        count = 0
        for alert in self._alerts:
            created_at = parse_iso(alert.get("created_at"))
            if created_at is None or created_at < cutoff:
                continue
            details = alert.get("details", {})
            if details.get("probe_id") in probe_ids:
                count += 1
        return count

    def get_executive_summary(self, env: str, range_value: str) -> dict:
        with self._lock:
            probes = [probe for probe in self._items if env == "all" or probe.get("env") == env]
            lv_probes = [probe for probe in probes if "language" in str(probe.get("app_group", "")).lower()]
            ip_probes = [probe for probe in probes if "ip" in str(probe.get("app_group", "")).lower()]

            def to_panel_items(items: list[dict]) -> list[dict]:
                if not items:
                    return [{"name": "No mapped probes", "load": 0, "status": "healthy"}]
                panel = []
                for item in items[:3]:
                    load = int(min(100, max(0, round((item.get("latency_ms", 0) or 0) / 50))))
                    panel.append({"name": item.get("name", item.get("target", "Unknown")), "load": load, "status": item.get("status", "unknown")})
                return panel

            any_degraded = any(probe.get("status") != "healthy" for probe in probes)

            return {
                "env": env,
                "range": range_value,
                "headline": "Some systems need attention" if any_degraded else "All production systems healthy",
                "updated_at": now_iso(),
                "language_vault": {
                    "health": "degraded" if any(probe.get("status") != "healthy" for probe in lv_probes) else "healthy",
                    "clusters": to_panel_items(lv_probes),
                    "availability_24h": self._group_availability(lv_probes, 24 * 3600, env),
                    "availability_7d": self._group_availability(lv_probes, 7 * 24 * 3600, env),
                    "alerts_last_24h": self._alerts_last_24h(lv_probes, env),
                },
                "ip_vault": {
                    "health": "degraded" if any(probe.get("status") != "healthy" for probe in ip_probes) else "healthy",
                    "apps": to_panel_items(ip_probes),
                    "availability_24h": self._group_availability(ip_probes, 24 * 3600, env),
                    "availability_7d": self._group_availability(ip_probes, 7 * 24 * 3600, env),
                    "alerts_last_24h": self._alerts_last_24h(ip_probes, env),
                },
            }

    def get_uptime_report(self, period: str, env: str, date: str, sort_by: str, sort_dir: str) -> dict:
        seconds_map = {
            "daily": 24 * 3600,
            "weekly": 7 * 24 * 3600,
            "monthly": 30 * 24 * 3600,
        }
        window_seconds = seconds_map.get(period, 24 * 3600)

        with self._lock:
            probes = [probe for probe in self._items if env == "all" or probe.get("env") == env]
            cards: list[dict] = []
            app_groups = set()
            excellent = 0
            good = 0

            for probe in probes:
                app_groups.add(str(probe.get("app_group", "Unassigned")))
                history = self._history_for_probe_window(probe["id"], window_seconds, env)
                if history:
                    up = sum(1 for event in history if event.get("status") == "healthy")
                    uptime = (up / len(history)) * 100
                else:
                    uptime = 100.0 if probe.get("status") == "healthy" else 0.0

                if uptime >= 99.9:
                    excellent += 1
                elif uptime >= 99.0:
                    good += 1

                cards.append({"name": probe.get("name", probe.get("target", "Unknown")), "uptime": round(uptime, 2)})

            if sort_by not in {"name", "uptime"}:
                sort_by = "uptime"
            cards.sort(key=lambda row: row[sort_by], reverse=sort_dir == "desc")

            avg_uptime = round(sum(card["uptime"] for card in cards) / len(cards), 2) if cards else 100.0

            return {
                "period": period,
                "env": env,
                "date": date,
                "updated_at": now_iso(),
                "avg_uptime": avg_uptime,
                "app_groups": len(app_groups),
                "excellent": excellent,
                "good": good,
                "sort_by": sort_by,
                "sort_dir": sort_dir,
                "cards": cards,
            }


ping_store = PingStore()
