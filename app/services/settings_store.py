from __future__ import annotations

import threading
from copy import deepcopy
from datetime import datetime


LOCKED_COMPANY_NAME = "BIgvision - Big Language Solutions"


def _now_label() -> str:
    return datetime.now().strftime("%I:%M:%S %p").lstrip("0")


def _initial_settings() -> dict[str, dict]:
    return {
        "branding": {
            "theme": "big_light",
            "company_name": LOCKED_COMPANY_NAME,
            "logo_url": "https://...",
        },
        "thresholds": {
            "policy_id": "policy-v2",
            "version": 3,
            "created": "5/28/2026, 4:31:18 PM",
            "created_by": "::ffff:100.100.0.34",
            "reason": "Reduce alert noise: raise breach threshold to 15 min, repeat every 30 min",
            "global": {
                "p95_warn_ms": 500,
                "p95_crit_ms": 2000,
                "cpu_warn_pct": 70,
                "cpu_crit_pct": 90,
                "memory_warn_pct": 50,
                "memory_crit_pct": 95,
                "cert_warn_days": 15,
                "cert_crit_days": 2,
            },
        },
        "integrations": {
            "teams": {
                "enabled": True,
                "send_degraded": True,
                "send_unhealthy": True,
                "send_cert_expiry": True,
                "include_metrics": True,
                "channels": [
                    {"name": "NOC Alerts - IP Vault", "filter": "blpv-*, blpvsset-*, sset-*"},
                    {"name": "NOC Alerts - Language Vault", "filter": "ca-ble-*, bigle-*, pts-lms-*"},
                    {"name": "NOC Alerts - Virtual Interpreter", "filter": "ca-vi-*, sva-vi-*, vi-*"},
                    {"name": "NOC Alerts - InterPVault", "filter": "ca-ins-*, ims-*"},
                    {"name": "NOC Alerts - Medix", "filter": "medix-*, aks-medix-*"},
                ],
            },
            "pagerduty": {
                "enabled": False,
                "integration_key_env": "PD_INTEGRATION_KEY",
                "trigger_unhealthy": False,
                "trigger_degraded": False,
                "auto_resolve_healthy": False,
            },
            "jira": {
                "enabled": True,
                "cloud_url": "https://biglanguage.atlassian.net",
                "project_key": "BI",
                "api_token_env": "JIRA_API_TOKEN",
            },
            "message_queue": {
                "enabled": False,
                "sink_type": "none",
                "dry_run": True,
            },
        },
        "reports": {
            "schedule": {
                "daily": "0 6 * * *",
                "weekly": "0 7 * * 1",
                "monthly": "0 8 1 * *",
            },
            "sla_documentation_url": "https://...",
            "email": {
                "allow_on_demand": True,
                "enabled": True,
                "smtp_host_env": "SMTP_HOST",
                "recipients": "deepak.singh@biglanguage.com",
            },
            "webhook": {
                "enabled": True,
                "webhook_env_name": "https://defaulta70bba3aa9894eeeeaacdc0017",
            },
        },
        "diagnostics": {
            "last_checked": _now_label(),
            "platform": {
                "uptime": "3m 55s",
                "memory_heap": "99 MB",
                "rss": "191 MB",
                "node": "v20.20.2",
            },
            "settings": {
                "file": "settings.json",
                "path": "/mnt/settings/settings.json",
            },
            "cache": {
                "hit_rate": "41%",
                "entries": "31 / 500",
                "stale_refreshes": 6,
            },
            "dead_letter_queue": {
                "undelivered_alerts": 0,
            },
            "pollers": [
                {"name": "Alert Loop", "ago": "2m ago", "details": "57/57 apps", "ticks": "1 ticks"},
                {"name": "Uptime Prober", "ago": "7s ago", "details": "24 probes", "ticks": "16 ticks"},
            ],
            "connectivity": [
                {"name": "Microsoft Teams", "meta": "5 channels"},
                {"name": "Jira Service Desk", "meta": "https://biglanguage.atlassian.net"},
                {"name": "Redis Cache", "meta": "Connected - 1ms latency"},
                {"name": "PagerDuty", "meta": "disabled"},
                {"name": "Message Queue", "meta": "disabled"},
            ],
        },
        "discovery": {
            "resource_types": [
                {"name": "Container Apps", "selected": True},
                {"name": "Virtual Machines", "selected": True},
                {"name": "SQL Servers", "selected": True},
                {"name": "AKS Clusters", "selected": True},
                {"name": "Function Apps", "selected": True},
                {"name": "Certificates & Secrets", "selected": True},
            ],
            "last_scan": "Never",
            "last_result": "No scans yet",
        },
        "monitors": {
            "groups": [
                {
                    "name": "Language Express",
                    "items": [
                        {"name": "ca-ble-uat-wus2-api", "type": "APP", "muted": False},
                        {"name": "ca-ble-prod-wus2-api", "type": "APP", "muted": False},
                    ],
                },
                {
                    "name": "IPVault",
                    "items": [
                        {"name": "blpv-ca-api-dev-we", "type": "APP", "muted": False},
                        {"name": "blpv-ca-api-quote-dev-we", "type": "APP", "muted": False},
                    ],
                },
            ]
        },
        "cert_monitor": {
            "enabled": True,
            "reminder_thresholds_csv": "60, 30, 14, 7, 1, 0",
            "scan_cadence": "Daily",
            "primary_channel_name": "NOC Alerts - Language Vault",
            "escalation_channel_name": "NOC Alerts - Language Vault",
            "discover_azure_edge_ingress_tls": True,
            "discover_kubernetes_certs_tokens": True,
            "discover_identity_external_creds": True,
        },
        "users": {
            "items": [],
        },
        "auth": {
            "mode": "admin_password",
        },
        "gcp": {
            "project_ids": "pts-lms-prod, pts-lms-uk, bigls-cf-ai",
            "credential_note": "WIF Credential: kv-xrv-mon/gcp-wif-credentials",
            "service_account": "xrv-monitoring@pts-lms-prod.iam.gserviceaccount.com",
            "wif_pool": "xrv-pool (pts-lms-prod)",
            "bound_to_azure_mi": "6abad1b (x-ray-vision system identity)",
        },
        "extended_view": {
            "elk_url": "https://your-elk-host:9200",
            "elk_user": "elastic",
            "elk_password": "********",
            "interpvault_index": "interpvault-*",
            "apm_index": "apm-*",
            "connection_note": "Connection not persisted in Settings. ELK credentials are read from environment variables at runtime.",
        },
    }


class SettingsStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data = _initial_settings()
        self._next_user_id = 1

    def get_all(self) -> dict[str, dict]:
        with self._lock:
            branding = self._data.get("branding")
            if isinstance(branding, dict):
                branding.pop("accent_color", None)
                branding["company_name"] = LOCKED_COMPANY_NAME
            return deepcopy(self._data)

    def update_section(self, section: str, data: dict) -> dict:
        with self._lock:
            if section == "thresholds":
                current = self._data[section]
                current["global"] = deepcopy(data.get("global", current.get("global", {})))
                current["version"] = int(current.get("version", 0)) + 1
                current["created"] = datetime.now().strftime("%m/%d/%Y, %I:%M:%S %p").replace("/0", "/").replace(", 0", ", ")
                current["reason"] = str(data.get("reason") or current.get("reason") or "")
                return deepcopy(current)

            if section == "branding":
                next_data = deepcopy(data)
                if isinstance(next_data, dict):
                    next_data.pop("accent_color", None)
                    next_data["company_name"] = LOCKED_COMPANY_NAME
                self._data[section] = next_data
                return deepcopy(self._data[section])

            self._data[section] = deepcopy(data)
            return deepcopy(self._data[section])

    def run_diagnostics_checks(self) -> dict:
        with self._lock:
            self._data["diagnostics"]["last_checked"] = _now_label()
            return {"ok": True}

    def discovery_select_all(self, selected: bool) -> None:
        with self._lock:
            for item in self._data["discovery"]["resource_types"]:
                item["selected"] = selected

    def discovery_toggle(self, resource_name: str) -> bool:
        with self._lock:
            for item in self._data["discovery"]["resource_types"]:
                if item["name"] == resource_name:
                    item["selected"] = not item["selected"]
                    return True
        return False

    def discovery_scan(self) -> str:
        with self._lock:
            selected = [item["name"] for item in self._data["discovery"]["resource_types"] if item["selected"]]
            self._data["discovery"]["last_scan"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._data["discovery"]["last_result"] = f"Scanned {len(selected)} resource types"
            return self._data["discovery"]["last_result"]

    def toggle_monitor_mute(self, group_name: str, item_name: str) -> bool:
        with self._lock:
            for group in self._data["monitors"]["groups"]:
                if group["name"] != group_name:
                    continue
                for item in group["items"]:
                    if item["name"] == item_name:
                        item["muted"] = not item.get("muted", False)
                        return True
        return False

    def add_user(self, email: str, role: str) -> dict:
        with self._lock:
            users = self._data["users"]["items"]
            for user in users:
                if user["email"].lower() == email.lower():
                    user["role"] = role
                    return deepcopy(user)
            item = {"id": f"u{self._next_user_id}", "email": email, "role": role}
            self._next_user_id += 1
            users.append(item)
            return deepcopy(item)


settings_store = SettingsStore()
