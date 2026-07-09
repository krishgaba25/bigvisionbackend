from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from app.core.config import settings

PBKDF2_ITERATIONS = 600_000
PBKDF2_ALGORITHM = "sha256"


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_{PBKDF2_ALGORITHM}${PBKDF2_ITERATIONS}${salt}${derived}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        scheme, iterations_raw, salt, expected_hash = hashed_password.split("$", 3)
    except ValueError:
        return False

    if not scheme.startswith("pbkdf2_"):
        return False

    algorithm = scheme.replace("pbkdf2_", "", 1)
    if algorithm != PBKDF2_ALGORITHM:
        return False

    try:
        iterations = int(iterations_raw)
    except ValueError:
        return False

    derived = hashlib.pbkdf2_hmac(
        algorithm,
        plain_password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(derived, expected_hash)


def create_access_token(
    subject: str,
    *,
    role: str | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    expiry = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.auth_access_token_ttl_minutes)
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": expiry,
        "iat": datetime.now(timezone.utc),
        "type": "access",
    }
    if role:
        payload["role"] = role
    return jwt.encode(payload, settings.auth_jwt_secret_key, algorithm=settings.auth_jwt_algorithm)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            settings.auth_jwt_secret_key,
            algorithms=[settings.auth_jwt_algorithm],
        )
    except JWTError as exc:
        raise ValueError("Invalid access token") from exc


def encrypt_secret(value: str) -> str:
    if not settings.integration_secret_encryption_key:
        raise ValueError("Integration secret encryption key is not configured")
    try:
        cipher = Fernet(settings.integration_secret_encryption_key.encode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid integration secret encryption key") from exc
    token = cipher.encrypt(value.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_secret(value: str) -> str:
    if not settings.integration_secret_encryption_key:
        raise ValueError("Integration secret encryption key is not configured")
    try:
        cipher = Fernet(settings.integration_secret_encryption_key.encode("utf-8"))
        plain = cipher.decrypt(value.encode("utf-8"))
    except InvalidToken as exc:
        raise ValueError("Invalid encrypted secret") from exc
    except Exception as exc:
        raise ValueError("Invalid integration secret encryption key") from exc
    return plain.decode("utf-8")
