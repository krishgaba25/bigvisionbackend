from __future__ import annotations

import logging
from typing import Any

from app.core.service_errors import bad_request, conflict, not_implemented
from app.core.security import encrypt_secret
from app.integrations.gcp.auth import validate_gcp_credentials
from app.schemas.integrations import (
    AzureIntegrationConnectRequest,
    AzureIntegrationTestRequest,
    CloudIntegrationListResponse,
    CloudIntegrationResponse,
    GcpIntegrationConnectRequest,
    GcpIntegrationTestRequest,
    IntegrationTestResponse,
)
from app.services.azure_auth_service import azure_auth_service
from app.services.admin_audit import audit_admin_action
from app.services.cloud_integration_store import cloud_integration_store

logger = logging.getLogger(__name__)


class CloudIntegrationService:
    async def connect_azure(
        self,
        payload: AzureIntegrationConnectRequest,
        *,
        actor_email: str,
    ) -> CloudIntegrationResponse:
        valid, message = await azure_auth_service.validate_client_secret_credentials(
            tenant_id=payload.tenant_id,
            client_id=payload.client_id,
            client_secret=payload.client_secret,
        )
        if not valid:
            raise bad_request(message, code="azure_validation_failed")

        encrypted_secret = encrypt_secret(payload.client_secret)
        try:
            document = await cloud_integration_store.create_integration(
                provider="azure",
                tenant_id=payload.tenant_id,
                subscription_id=payload.subscription_id,
                client_id=payload.client_id,
                encrypted_client_secret=encrypted_secret,
                status="connected",
            )
        except ValueError as exc:
            raise conflict(str(exc), code="integration_exists") from exc

        await audit_admin_action(
            actor_email=actor_email,
            action="connect_integration",
            target=document.id,
            metadata={"provider": "azure", "subscription_id": payload.subscription_id},
        )
        return self._to_response(document)

    async def test_azure(self, payload: AzureIntegrationTestRequest) -> IntegrationTestResponse:
        valid, message = await azure_auth_service.validate_client_secret_credentials(
            tenant_id=payload.tenant_id,
            client_id=payload.client_id,
            client_secret=payload.client_secret,
        )
        return IntegrationTestResponse(
            provider="azure",
            success=valid,
            message=message,
            metadata={"subscription_id": payload.subscription_id},
        )

    async def connect_gcp(
        self,
        payload: GcpIntegrationConnectRequest,
        *,
        actor_email: str,
    ) -> IntegrationTestResponse:
        valid, message = await validate_gcp_credentials(
            project_id=payload.project_id,
            client_id=payload.client_id,
            client_secret=payload.client_secret,
        )
        logger.info("Admin %s attempted GCP integration connect for project %s", actor_email, payload.project_id)
        _ = valid
        raise not_implemented(message, code="gcp_not_implemented")

    async def test_gcp(self, payload: GcpIntegrationTestRequest) -> IntegrationTestResponse:
        valid, message = await validate_gcp_credentials(
            project_id=payload.project_id,
            client_id=payload.client_id,
            client_secret=payload.client_secret,
        )
        return IntegrationTestResponse(
            provider="gcp",
            success=valid,
            message=message,
            metadata={"project_id": payload.project_id},
        )

    async def list_integrations(self) -> CloudIntegrationListResponse:
        items = await cloud_integration_store.list_integrations()
        return CloudIntegrationListResponse(items=[self._to_response(item) for item in items])

    async def delete_integration(self, integration_id: str, *, actor_email: str) -> bool:
        deleted = await cloud_integration_store.delete_integration(integration_id)
        if deleted:
            await audit_admin_action(
                actor_email=actor_email,
                action="delete_integration",
                target=integration_id,
                metadata={"provider": "azure_or_gcp"},
            )
        return deleted

    @staticmethod
    def _to_response(document: Any) -> CloudIntegrationResponse:
        return CloudIntegrationResponse(
            id=document.id,
            provider=document.provider,
            tenant_id=document.tenant_id,
            subscription_id=document.subscription_id,
            client_id=document.client_id,
            status=document.status,
            last_connection=document.last_connection,
            created_at=document.created_at,
            updated_at=document.updated_at,
        )


cloud_integration_service = CloudIntegrationService()
