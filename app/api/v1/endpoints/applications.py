from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status

from app.api.error_handlers import raise_http_from_service_error
from app.api.deps import CurrentAdminUser, CurrentUser
from app.core.service_errors import ServiceError
from app.schemas.applications import (
    ApplicationListResponse,
    ApplicationRegisterRequest,
    ApplicationResponse,
    ApplicationUpdateRequest,
)
from app.schemas.auth import UserDocument
from app.services.application_service import application_service

router = APIRouter()


@router.get("")
async def list_applications(_: UserDocument = CurrentUser) -> ApplicationListResponse:
    return await application_service.list_applications()


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register_application(
    payload: ApplicationRegisterRequest,
    current_user: UserDocument = CurrentAdminUser,
) -> ApplicationResponse:
    try:
        return await application_service.register_application(payload, actor_email=current_user.email)
    except ServiceError as exc:
        raise_http_from_service_error(exc)


@router.put("/{application_id}")
async def update_application(
    application_id: str,
    payload: ApplicationUpdateRequest,
    current_user: UserDocument = CurrentAdminUser,
) -> ApplicationResponse:
    updated = await application_service.update_application(
        application_id,
        payload,
        actor_email=current_user.email,
    )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return updated


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    application_id: str,
    current_user: UserDocument = CurrentAdminUser,
) -> Response:
    deleted = await application_service.delete_application(application_id, actor_email=current_user.email)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
