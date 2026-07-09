from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status

from app.api.error_handlers import raise_http_from_service_error
from app.api.deps import CurrentAdminUser
from app.core.service_errors import ServiceError
from app.schemas.auth import UserDocument
from app.schemas.integrations import (
    AzureIntegrationConnectRequest,
    AzureIntegrationTestRequest,
    CloudIntegrationListResponse,
    CloudIntegrationResponse,
    GcpIntegrationConnectRequest,
    GcpIntegrationTestRequest,
    IntegrationTestResponse,
)
from app.services.cloud_integration_service import cloud_integration_service

router = APIRouter()


@router.post("/azure/connect", status_code=status.HTTP_201_CREATED)
async def connect_azure(
    payload: AzureIntegrationConnectRequest,
    current_user: UserDocument = CurrentAdminUser,
) -> CloudIntegrationResponse:
    try:
        return await cloud_integration_service.connect_azure(payload, actor_email=current_user.email)
    except ServiceError as exc:
        raise_http_from_service_error(exc)


@router.post("/azure/test")
async def test_azure(
    payload: AzureIntegrationTestRequest,
    _: UserDocument = CurrentAdminUser,
) -> IntegrationTestResponse:
    response = await cloud_integration_service.test_azure(payload)
    if not response.success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=response.message)
    return response


@router.post("/gcp/connect", status_code=status.HTTP_501_NOT_IMPLEMENTED)
async def connect_gcp(
    payload: GcpIntegrationConnectRequest,
    current_user: UserDocument = CurrentAdminUser,
) -> IntegrationTestResponse:
    try:
        await cloud_integration_service.connect_gcp(payload, actor_email=current_user.email)
    except ServiceError as exc:
        raise_http_from_service_error(exc)
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="GCP integration is not implemented yet")


@router.post("/gcp/test", status_code=status.HTTP_501_NOT_IMPLEMENTED)
async def test_gcp(
    payload: GcpIntegrationTestRequest,
    _: UserDocument = CurrentAdminUser,
) -> IntegrationTestResponse:
    response = await cloud_integration_service.test_gcp(payload)
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=response.message)


@router.get("")
async def list_integrations(_: UserDocument = CurrentAdminUser) -> CloudIntegrationListResponse:
    return await cloud_integration_service.list_integrations()


@router.delete("/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_integration(
    integration_id: str,
    current_user: UserDocument = CurrentAdminUser,
) -> Response:
    deleted = await cloud_integration_service.delete_integration(integration_id, actor_email=current_user.email)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
