from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.discovery import DiscoveredResource, ResourceType
from app.services.discovered_resource_store import discovered_resource_store
from app.schemas.monitoring import MonitoringCheckResult
from app.services.monitoring_store import monitoring_store


def _register_admin(client: TestClient, email: str, password: str = "Password123") -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Admin", "email": email, "password": password},
    )
    assert response.status_code == 201


def _seed_discovered_resource(*, resource_type: ResourceType) -> DiscoveredResource:
    suffix = str(uuid4())
    item = DiscoveredResource(
        resource_id=f"/subscriptions/sub-{suffix}/resourceGroups/rg-{suffix[:8]}/providers/Microsoft.Custom/{resource_type}/res-{suffix[:8]}",
        name=f"res-{suffix[:8]}",
        resource_type=resource_type,
        provider="azure",
        subscription=f"sub-{suffix}",
        resource_group=f"rg-{suffix[:8]}",
        region="eastus",
        metadata={"seeded": True},
        discovered_at=datetime.now(timezone.utc),
    )
    asyncio.run(discovered_resource_store.upsert_many([item]))
    return item


def test_dashboard_resources_and_summary() -> None:
    client = TestClient(app)
    _register_admin(client, email=f"admin-dash-{uuid4()}@example.com")

    pending_resource = _seed_discovered_resource(resource_type="app_services")
    registered_resource = _seed_discovered_resource(resource_type="sql_servers")

    register_response = client.post(
        "/api/v1/applications/register",
        json={
            "application_name": "Dashboard SQL App",
            "resource_id": registered_resource.resource_id,
            "provider": "azure",
            "resource_type": "sql_servers",
            "status": "active",
        },
    )
    assert register_response.status_code == 201
    created_app = register_response.json()

    update_response = client.put(
        f"/api/v1/applications/{created_app['id']}",
        json={"status": "disabled"},
    )
    assert update_response.status_code == 200

    asyncio.run(
        monitoring_store.record_result(
            application_id=created_app["id"],
            resource_id=registered_resource.resource_id,
            result=MonitoringCheckResult(
                check_type="ping",
                status="unhealthy",
                message="HTTP 503",
                details={"status_code": 503},
            ),
        )
    )

    resources_response = client.get("/api/v1/dashboard/resources")
    assert resources_response.status_code == 200
    resources_payload = resources_response.json()
    assert resources_payload["total"] >= 2

    matching_pending = [
        item for item in resources_payload["items"] if item["resource_id"] == pending_resource.resource_id
    ]
    assert matching_pending
    assert matching_pending[0]["status"] == "pending_registration"

    matching_registered = [
        item for item in resources_payload["items"] if item["resource_id"] == registered_resource.resource_id
    ]
    assert matching_registered
    assert matching_registered[0]["status"] == "registered"
    assert matching_registered[0]["monitor_status"] == "unhealthy"
    assert matching_registered[0]["checks"]["ping"] == "unhealthy"

    summary_response = client.get("/api/v1/dashboard/summary")
    assert summary_response.status_code == 200
    summary = summary_response.json()
    assert summary["discovered_resources"] >= 2
    assert summary["registered_applications"] >= 1
    assert summary["pending_registration"] >= 1
    assert summary["unhealthy"] >= 1


def test_dashboard_requires_authentication() -> None:
    client = TestClient(app)

    resources_response = client.get("/api/v1/dashboard/resources")
    summary_response = client.get("/api/v1/dashboard/summary")

    assert resources_response.status_code == 401
    assert summary_response.status_code == 401
