from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock
from unittest.mock import patch
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import settings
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


def test_azure_integration_admin_lifecycle() -> None:
    client = TestClient(app)
    settings.integration_secret_encryption_key = Fernet.generate_key().decode("utf-8")

    _register_admin(client, email=f"admin-{uuid4()}@example.com")

    with patch(
        "app.services.cloud_integration_service.azure_auth_service.validate_client_secret_credentials",
        new=AsyncMock(return_value=(True, "ok")),
    ):
        connect_response = client.post(
            "/api/v1/integrations/azure/connect",
            json={
                "tenant_id": "tenant-1",
                "subscription_id": "sub-1",
                "client_id": "client-1",
                "client_secret": "super-secret",
            },
        )
        assert connect_response.status_code == 201
        connected = connect_response.json()
        assert connected["provider"] == "azure"
        assert connected["client_id"] == "client-1"

        list_response = client.get("/api/v1/integrations")
        assert list_response.status_code == 200
        listed = list_response.json()["items"]
        assert any(item["id"] == connected["id"] for item in listed)

        delete_response = client.delete(f"/api/v1/integrations/{connected['id']}")
        assert delete_response.status_code == 204


def test_integration_routes_require_admin_role() -> None:
    client = TestClient(app)
    settings.integration_secret_encryption_key = Fernet.generate_key().decode("utf-8")

    _create_viewer_and_login(client, email=f"viewer-{uuid4()}@example.com")

    response = client.post(
        "/api/v1/integrations/azure/connect",
        json={
            "tenant_id": "tenant-2",
            "subscription_id": "sub-2",
            "client_id": "client-2",
            "client_secret": "secret",
        },
    )
    assert response.status_code == 403


def test_gcp_routes_are_stubbed() -> None:
    client = TestClient(app)
    _register_admin(client, email=f"admin-gcp-{uuid4()}@example.com")

    connect_response = client.post(
        "/api/v1/integrations/gcp/connect",
        json={"project_id": "proj-1", "client_id": "gcp-client", "client_secret": "gcp-secret"},
    )
    assert connect_response.status_code == 501

    test_response = client.post(
        "/api/v1/integrations/gcp/test",
        json={"project_id": "proj-1", "client_id": "gcp-client", "client_secret": "gcp-secret"},
    )
    assert test_response.status_code == 501
