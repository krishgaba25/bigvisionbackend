from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def _register(client: TestClient, email: str = "admin@example.com", password: str = "Password123"):
    return client.post(
        "/api/v1/auth/register",
        json={"name": "Admin User", "email": email, "password": password},
    )


def test_register_and_login_flow() -> None:
    client = TestClient(app)

    register_response = _register(client)
    assert register_response.status_code == 201
    payload = register_response.json()
    assert payload["user"]["email"] == "admin@example.com"
    assert settings.auth_cookie_name in register_response.cookies

    me_response = client.get("/api/v1/auth/me")
    assert me_response.status_code == 200
    assert me_response.json()["email"] == "admin@example.com"

    logout_response = client.post("/api/v1/auth/logout")
    assert logout_response.status_code == 200
    assert logout_response.json()["ok"] is True


def test_duplicate_registration_rejected() -> None:
    client = TestClient(app)
    first = _register(client, email="dup@example.com")
    assert first.status_code == 201

    second = _register(client, email="dup@example.com")
    assert second.status_code == 409


def test_login_rejects_invalid_credentials() -> None:
    client = TestClient(app)
    _register(client, email="invalid-login@example.com")

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "invalid-login@example.com", "password": "WrongPassword123"},
    )
    assert bad_login.status_code == 401


def test_protected_route_requires_auth() -> None:
    client = TestClient(app)

    without_auth = client.get("/api/v1/settings")
    assert without_auth.status_code == 401

    _register(client, email="auth-route@example.com")
    with_auth = client.get("/api/v1/settings")
    assert with_auth.status_code == 200
