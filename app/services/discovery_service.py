from __future__ import annotations

from collections.abc import Awaitable, Callable

from app.schemas.discovery import DiscoveryScanRequest, DiscoveryScanResponse, DiscoveredResource, ResourceType
from app.services.admin_audit import audit_admin_action
from app.services.discovered_resource_store import discovered_resource_store

AzureScanner = Callable[[str], Awaitable[list[DiscoveredResource]]]


class DiscoveryService:
    def __init__(self) -> None:
        # Imported lazily to avoid import cycles and keep scanner modules isolated.
        from app.integrations.azure.aks import scan_aks
        from app.integrations.azure.app_services import scan_app_services
        from app.integrations.azure.certificates import scan_certificates
        from app.integrations.azure.container_apps import scan_container_apps
        from app.integrations.azure.function_apps import scan_function_apps
        from app.integrations.azure.key_vaults import scan_key_vaults
        from app.integrations.azure.sql import scan_sql_servers
        from app.integrations.azure.storage_accounts import scan_storage_accounts
        from app.integrations.azure.vm import scan_virtual_machines

        self._azure_scanners: dict[ResourceType, AzureScanner] = {
            "aks": lambda subscription_id: scan_aks(subscription_id=subscription_id),
            "container_apps": lambda subscription_id: scan_container_apps(subscription_id=subscription_id),
            "sql_servers": lambda subscription_id: scan_sql_servers(subscription_id=subscription_id),
            "virtual_machines": lambda subscription_id: scan_virtual_machines(subscription_id=subscription_id),
            "function_apps": lambda subscription_id: scan_function_apps(subscription_id=subscription_id),
            "key_vaults": lambda subscription_id: scan_key_vaults(subscription_id=subscription_id),
            "certificates": lambda subscription_id: scan_certificates(subscription_id=subscription_id),
            "app_services": lambda subscription_id: scan_app_services(subscription_id=subscription_id),
            "storage_accounts": lambda subscription_id: scan_storage_accounts(subscription_id=subscription_id),
        }

    async def scan(self, payload: DiscoveryScanRequest, *, actor_email: str) -> DiscoveryScanResponse:
        selected = payload.selected_resource_types
        if not selected:
            selected = list(self._azure_scanners.keys())

        if payload.provider == "azure":
            resources = await self._scan_azure(selected)
        else:
            resources = await self._scan_gcp(selected)

        if resources:
            await discovered_resource_store.upsert_many(resources)

        await audit_admin_action(
            actor_email=actor_email,
            action="run_discovery_scan",
            target=payload.provider,
            metadata={
                "selected_resource_types": selected,
                "discovered_count": len(resources),
            },
        )

        return DiscoveryScanResponse(
            provider=payload.provider,
            selected_resource_types=selected,
            discovered_count=len(resources),
            resources=resources,
        )

    async def _scan_azure(self, selected: list[ResourceType]) -> list[DiscoveredResource]:
        # Phase 3 uses sample subscription binding; integration lookup lands in Phase 4 persistence layer.
        subscription_id = "sample-subscription"
        resources: list[DiscoveredResource] = []
        for resource_type in selected:
            scanner = self._azure_scanners.get(resource_type)
            if scanner is None:
                continue
            resources.extend(await scanner(subscription_id))
        return resources

    async def _scan_gcp(self, selected: list[ResourceType]) -> list[DiscoveredResource]:
        from app.integrations.gcp.discovery import scan_resources

        resources: list[DiscoveredResource] = []
        for resource_type in selected:
            resources.extend(await scan_resources(resource_type=resource_type))
        return resources


discovery_service = DiscoveryService()
