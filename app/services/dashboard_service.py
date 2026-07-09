from __future__ import annotations

from app.schemas.dashboard import (
    DashboardResourceItem,
    DashboardResourcesResponse,
    DashboardSummaryResponse,
)
from app.services.application_store import application_store
from app.services.discovered_resource_store import discovered_resource_store
from app.services.monitoring_store import monitoring_store


class DashboardService:
    async def get_resources(self) -> DashboardResourcesResponse:
        discovered = await discovered_resource_store.list_resources()
        applications = await application_store.list_applications()
        monitoring_states = await monitoring_store.list_latest_states()
        app_by_resource_id = {app.resource_id: app for app in applications}
        checks_by_app_id: dict[str, dict[str, str]] = {}
        for state in monitoring_states:
            checks_by_app_id.setdefault(state.application_id, {})[state.check_type] = state.status

        items: list[DashboardResourceItem] = []
        for resource in discovered:
            application = app_by_resource_id.get(resource.resource_id)
            check_statuses = checks_by_app_id.get(application.id, {}) if application else {}
            monitor_status = "unknown"
            if check_statuses:
                if any(value == "unhealthy" for value in check_statuses.values()):
                    monitor_status = "unhealthy"
                elif all(value == "healthy" for value in check_statuses.values()):
                    monitor_status = "healthy"
            items.append(
                DashboardResourceItem(
                    resource_id=resource.resource_id,
                    name=resource.name,
                    provider=resource.provider,
                    resource_type=resource.resource_type,
                    subscription=resource.subscription,
                    resource_group=resource.resource_group,
                    region=resource.region,
                    status="registered" if application else "pending_registration",
                    discovered_at=resource.discovered_at,
                    application_id=application.id if application else None,
                    application_name=application.application_name if application else None,
                    monitor_status=monitor_status,
                    checks=check_statuses,
                )
            )

        return DashboardResourcesResponse(total=len(items), items=items)

    async def get_summary(self) -> DashboardSummaryResponse:
        discovered = await discovered_resource_store.list_resources()
        applications = await application_store.list_applications()
        monitoring_states = await monitoring_store.list_latest_states()

        discovered_count = len(discovered)
        registered_count = len(applications)
        pending_registration = max(0, discovered_count - registered_count)

        checks_by_app_id: dict[str, list[str]] = {}
        for state in monitoring_states:
            checks_by_app_id.setdefault(state.application_id, []).append(state.status)

        healthy_count = 0
        unhealthy_count = 0
        for app in applications:
            checks = checks_by_app_id.get(app.id, [])
            if not checks:
                continue
            if any(item == "unhealthy" for item in checks):
                unhealthy_count += 1
            elif all(item == "healthy" for item in checks):
                healthy_count += 1

        return DashboardSummaryResponse(
            total_resources=discovered_count,
            registered_applications=registered_count,
            discovered_resources=discovered_count,
            healthy=healthy_count,
            unhealthy=unhealthy_count,
            pending_registration=pending_registration,
        )


dashboard_service = DashboardService()
