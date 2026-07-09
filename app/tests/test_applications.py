from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.main import app
from app.schemas.discovery import CloudProvider, DiscoveredResource, ResourceType
from app.services.discovered_resource_store import discovered_resource_store
from app.services.user_store import user_store


def _register_admin(client: TestClient, email: str, password: str = "Password123") -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Admin", "email": email, "password": password},
    )
    assert response.status_code == 201


def _create_viewer_and_login(client: TestClient, email: str, password: str = "Password123") -> None:
    asyncio.run(
        user_store.create_user(
            name="Viewer",
            email=email,
            password_hash=hash_password(password),
            role="viewer",
        )
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200


def _seed_discovered_resource(*, provider: CloudProvider, resource_type: ResourceType) -> DiscoveredResource:
    suffix = str(uuid4())
    resource = DiscoveredResource(
        resource_id=f"/subscriptions/sub-{suffix}/resourceGroups/rg-{suffix[:8]}/providers/Microsoft.Custom/{resource_type}/res-{suffix[:8]}",
        name=f"res-{suffix[:8]}",
        resource_type=resource_type,
        provider=provider,
        subscription=f"sub-{suffix}",
        resource_group=f"rg-{suffix[:8]}",
        region="eastus",
        metadata={"seeded": True},
        discovered_at=datetime.now(timezone.utc),
    )
    asyncio.run(discovered_resource_store.upsert_many([resource]))
    return resource


def test_application_register_update_delete_lifecycle() -> None:
    client = TestClient(app)
    _register_admin(client, email=f"admin-apps-{uuid4()}@example.com")
    discovered = _seed_discovered_resource(provider="azure", resource_type="aks")

    register_response = client.post(
        "/api/v1/applications/register",
        json={
            "application_name": "BIGvision AKS App",
            "resource_id": discovered.resource_id,
            "provider": "azure",
            "resource_type": "aks",
            "cluster_name": "aks-cluster-1",
            "namespace": "bigvision",
            "url": "https://bigvision.local",
            "database": "noc",
            "monitoring_enabled": False,
            "ping_enabled": True,
            "ssl_enabled": True,
            "logs_enabled": False,
            "sql_enabled": False,
            "kubernetes_enabled": True,
            "status": "active",
        },
    )
    assert register_response.status_code == 201
    created = register_response.json()

    list_response = client.get("/api/v1/applications")
    assert list_response.status_code == 200
    assert any(item["id"] == created["id"] for item in list_response.json()["items"])

    update_response = client.put(
        f"/api/v1/applications/{created['id']}",
        json={"application_name": "BIGvision AKS App Updated", "logs_enabled": True, "status": "paused"},
    )
    assert update_response.status_code == 200
    updated = update_response.json()
    assert updated["application_name"] == "BIGvision AKS App Updated"
    assert updated["logs_enabled"] is True
    assert updated["status"] == "paused"

    delete_response = client.delete(f"/api/v1/applications/{created['id']}")
    assert delete_response.status_code == 204


def test_application_registration_rejects_unknown_discovered_resource() -> None:
    client = TestClient(app)
    _register_admin(client, email=f"admin-apps-missing-{uuid4()}@example.com")

    response = client.post(
        "/api/v1/applications/register",
        json={
            "application_name": "Unknown Resource App",
            "resource_id": f"/missing/{uuid4()}",
            "provider": "azure",
            "resource_type": "sql_servers",
        },
    )
    assert response.status_code == 400


def test_application_registration_prevents_duplicates() -> None:
    client = TestClient(app)
    _register_admin(client, email=f"admin-apps-dupe-{uuid4()}@example.com")
    discovered = _seed_discovered_resource(provider="azure", resource_type="sql_servers")

    payload = {
        "application_name": "SQL App",
        "resource_id": discovered.resource_id,
        "provider": "azure",
        "resource_type": "sql_servers",
    }

    first = client.post("/api/v1/applications/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/v1/applications/register", json=payload)
    assert second.status_code == 409


def test_application_mutations_require_admin() -> None:
    client = TestClient(app)
    _create_viewer_and_login(client, email=f"viewer-apps-{uuid4()}@example.com")
    discovered = _seed_discovered_resource(provider="azure", resource_type="app_services")

    register_response = client.post(
        "/api/v1/applications/register",
        json={
            "application_name": "Viewer App",
            "resource_id": discovered.resource_id,
            "provider": "azure",
            "resource_type": "app_services",
        },
    )
    assert register_response.status_code == 403
