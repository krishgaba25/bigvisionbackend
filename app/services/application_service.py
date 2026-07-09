from __future__ import annotations

from typing import Any

from app.core.service_errors import bad_request, conflict
from app.schemas.applications import (
    ApplicationDocument,
    ApplicationListResponse,
    ApplicationRegisterRequest,
    ApplicationResponse,
    ApplicationUpdateRequest,
)
from app.services.admin_audit import audit_admin_action
from app.services.application_store import application_store
from app.services.discovered_resource_store import discovered_resource_store


class ApplicationService:
    async def list_applications(self) -> ApplicationListResponse:
        items = await application_store.list_applications()
        return ApplicationListResponse(items=[self._to_response(item) for item in items])

    async def register_application(
        self,
        payload: ApplicationRegisterRequest,
        *,
        actor_email: str,
    ) -> ApplicationResponse:
        discovered = await discovered_resource_store.find_by_resource(
            provider=payload.provider,
            resource_id=payload.resource_id,
        )
        if discovered is None:
            raise bad_request("Resource is not discovered and cannot be registered", code="resource_not_discovered")

        try:
            created = await application_store.create_application(payload)
        except ValueError as exc:
            raise conflict(str(exc), code="application_already_registered") from exc

        await audit_admin_action(
            actor_email=actor_email,
            action="register_application",
            target=created.id,
            metadata={"resource_id": created.resource_id, "provider": created.provider},
        )
        return self._to_response(created)

    async def update_application(
        self,
        application_id: str,
        payload: ApplicationUpdateRequest,
        *,
        actor_email: str,
    ) -> ApplicationResponse | None:
        updated = await application_store.update_application(application_id, payload)
        if updated is not None:
            await audit_admin_action(
                actor_email=actor_email,
                action="update_application",
                target=application_id,
                metadata={"status": updated.status},
            )
            return self._to_response(updated)
        return None

    async def delete_application(self, application_id: str, *, actor_email: str) -> bool:
        deleted = await application_store.delete_application(application_id)
        if deleted:
            await audit_admin_action(
                actor_email=actor_email,
                action="delete_application",
                target=application_id,
            )
        return deleted

    @staticmethod
    def _to_response(document: ApplicationDocument | Any) -> ApplicationResponse:
        return ApplicationResponse(
            id=document.id,
            application_name=document.application_name,
            resource_id=document.resource_id,
            provider=document.provider,
            resource_type=document.resource_type,
            cluster_name=document.cluster_name,
            namespace=document.namespace,
            url=document.url,
            database=document.database,
            monitoring_enabled=document.monitoring_enabled,
            ping_enabled=document.ping_enabled,
            ssl_enabled=document.ssl_enabled,
            logs_enabled=document.logs_enabled,
            sql_enabled=document.sql_enabled,
            kubernetes_enabled=document.kubernetes_enabled,
            status=document.status,
            created_at=document.created_at,
            updated_at=document.updated_at,
        )


application_service = ApplicationService()
