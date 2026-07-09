from __future__ import annotations

from fastapi import Cookie, Depends, Header, HTTPException, status

from app.core.config import settings
from app.core.security import decode_access_token
from app.schemas.auth import UserDocument
from app.services.user_store import user_store


def _bearer_from_header(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


def _resolve_token(auth_cookie: str | None, authorization: str | None) -> str:
    token = auth_cookie or _bearer_from_header(authorization)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return token


def _decode_token_payload(token: str) -> dict:
    try:
        return decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc


async def get_current_user(
    auth_cookie: str | None = Cookie(default=None, alias=settings.auth_cookie_name),
    authorization: str | None = Header(default=None),
) -> UserDocument:
    token = _resolve_token(auth_cookie, authorization)
    payload = _decode_token_payload(token)

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    user = await user_store.get_by_id(subject)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return user


async def get_current_admin_user(
    auth_cookie: str | None = Cookie(default=None, alias=settings.auth_cookie_name),
    authorization: str | None = Header(default=None),
) -> UserDocument:
    token = _resolve_token(auth_cookie, authorization)
    payload = _decode_token_payload(token)
    token_role = payload.get("role")
    if not isinstance(token_role, str) or token_role.lower() != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin privileges required")

    user = await get_current_user(auth_cookie=auth_cookie, authorization=authorization)
    if user.role.lower() != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin privileges required")

    return user


CurrentUser = Depends(get_current_user)
CurrentAdminUser = Depends(get_current_admin_user)
