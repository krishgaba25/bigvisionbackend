from __future__ import annotations

import asyncio
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.admin_audit_store import admin_audit_store


def _register_admin(client: TestClient, email: str, password: str = "Password123") -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Admin", "email": email, "password": password},
    )
    assert response.status_code == 201


def test_discovery_scan_writes_admin_audit_log() -> None:
    client = TestClient(app)
    email = f"admin-audit-discovery-{uuid4()}@example.com"
    _register_admin(client, email=email)

    response = client.post(
        "/api/v1/discovery/scan",
        json={"provider": "azure", "selected_resource_types": ["aks"]},
    )
    assert response.status_code == 200

    logs = asyncio.run(admin_audit_store.list_recent(limit=200))
    matches = [
        item
        for item in logs
        if item.actor_email == email and item.action == "run_discovery_scan" and item.target == "azure"
    ]
    assert matches
    assert matches[0].metadata.get("discovered_count") == 1


def test_application_register_writes_admin_audit_log() -> None:
    client = TestClient(app)
    email = f"admin-audit-app-{uuid4()}@example.com"
    _register_admin(client, email=email)

    scan_response = client.post(
        "/api/v1/discovery/scan",
        json={"provider": "azure", "selected_resource_types": ["sql_servers"]},
    )
    assert scan_response.status_code == 200
    resource = scan_response.json()["resources"][0]

    register_response = client.post(
        "/api/v1/applications/register",
        json={
            "application_name": "Audit SQL App",
            "resource_id": resource["resource_id"],
            "provider": resource["provider"],
            "resource_type": resource["resource_type"],
        },
    )
    assert register_response.status_code == 201

    logs = asyncio.run(admin_audit_store.list_recent(limit=200))
    matches = [
        item
        for item in logs
        if item.actor_email == email and item.action == "register_application"
    ]
    assert matches
    assert matches[0].metadata.get("resource_id") == resource["resource_id"]
