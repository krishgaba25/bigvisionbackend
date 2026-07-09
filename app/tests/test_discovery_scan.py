from __future__ import annotations

import asyncio
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.main import app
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


def test_discovery_scan_azure_selected_resources() -> None:
    client = TestClient(app)
    _register_admin(client, email=f"admin-discovery-{uuid4()}@example.com")

    response = client.post(
        "/api/v1/discovery/scan",
        json={"provider": "azure", "selected_resource_types": ["aks", "sql_servers"]},
    )
    assert response.status_code == 200

    payload = response.json()
    assert payload["provider"] == "azure"
    assert payload["selected_resource_types"] == ["aks", "sql_servers"]
    assert payload["discovered_count"] == 2
    assert len(payload["resources"]) == 2
    assert {item["resource_type"] for item in payload["resources"]} == {"aks", "sql_servers"}


def test_discovery_scan_azure_defaults_to_all_resource_types() -> None:
    client = TestClient(app)
    _register_admin(client, email=f"admin-discovery-all-{uuid4()}@example.com")

    response = client.post(
        "/api/v1/discovery/scan",
        json={"provider": "azure", "selected_resource_types": []},
    )
    assert response.status_code == 200

    payload = response.json()
    assert payload["provider"] == "azure"
    assert payload["discovered_count"] == 9
    assert len(payload["selected_resource_types"]) == 9
    assert len(payload["resources"]) == 9


def test_discovery_scan_gcp_returns_empty_stub_result() -> None:
    client = TestClient(app)
    _register_admin(client, email=f"admin-discovery-gcp-{uuid4()}@example.com")

    response = client.post(
        "/api/v1/discovery/scan",
        json={"provider": "gcp", "selected_resource_types": ["aks", "app_services"]},
    )
    assert response.status_code == 200

    payload = response.json()
    assert payload["provider"] == "gcp"
    assert payload["discovered_count"] == 0
    assert payload["resources"] == []


def test_discovery_scan_requires_admin() -> None:
    client = TestClient(app)
    _create_viewer_and_login(client, email=f"viewer-discovery-{uuid4()}@example.com")

    response = client.post(
        "/api/v1/discovery/scan",
        json={"provider": "azure", "selected_resource_types": ["aks"]},
    )
    assert response.status_code == 403
