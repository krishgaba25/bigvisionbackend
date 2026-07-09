from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.schemas.auth import AuthResponse, AuthUser, LoginRequest, RegisterRequest, UserDocument
from app.services.user_store import user_store

router = APIRouter()


@router.post("/login")
async def login(payload: LoginRequest, response: Response) -> AuthResponse:
    user = await user_store.get_by_email(payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    access_token = create_access_token(
        subject=user.id,
        role=user.role,
        expires_delta=timedelta(minutes=settings.auth_access_token_ttl_minutes),
    )
    _set_auth_cookie(response, access_token)

    return AuthResponse(
        access_token=access_token,
        user=AuthUser(id=user.id, name=user.name, email=user.email, role=user.role),
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, response: Response) -> AuthResponse:
    existing = await user_store.get_by_email(payload.email)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    user = await user_store.create_user(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )

    access_token = create_access_token(
        subject=user.id,
        role=user.role,
        expires_delta=timedelta(minutes=settings.auth_access_token_ttl_minutes),
    )
    _set_auth_cookie(response, access_token)

    return AuthResponse(
        access_token=access_token,
        user=AuthUser(id=user.id, name=user.name, email=user.email, role=user.role),
    )


@router.get("/me")
async def me(user: UserDocument = Depends(get_current_user)) -> AuthUser:
    return AuthUser(id=user.id, name=user.name, email=user.email, role=user.role)


@router.post("/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(
        key=settings.auth_cookie_name,
        domain=settings.auth_cookie_domain or None,
        path=settings.auth_cookie_path,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
    )
    return {"ok": True}


def _set_auth_cookie(response: Response, access_token: str) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=access_token,
        max_age=settings.auth_access_token_ttl_minutes * 60,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        domain=settings.auth_cookie_domain or None,
        path=settings.auth_cookie_path,
    )
