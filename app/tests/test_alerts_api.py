from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def _register(client: TestClient, email: str, password: str = "Password123") -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Admin User", "email": email, "password": password},
    )
    assert response.status_code == 201


def test_alert_rules_and_stats_endpoints() -> None:
    client = TestClient(app)
    _register(client, email="alerts-admin@example.com")

    rules_response = client.get("/api/v1/alerts/rules")
    assert rules_response.status_code == 200
    rules_payload = rules_response.json()
    assert rules_payload["total"] >= 7

    upsert_response = client.post(
        "/api/v1/alerts/rules",
        json={
            "kind": "cpu_high",
            "name": "CPU High",
            "description": "CPU threshold",
            "enabled": True,
            "severity": "high",
            "threshold_value": 80,
            "comparator": "gte",
            "consecutive_failures": 1,
        },
    )
    assert upsert_response.status_code == 201
    assert upsert_response.json()["threshold_value"] == 80

    stats_response = client.get("/api/v1/alerts/stats")
    assert stats_response.status_code == 200
    stats_payload = stats_response.json()
    assert "active_total" in stats_payload
    assert "by_kind" in stats_payload
