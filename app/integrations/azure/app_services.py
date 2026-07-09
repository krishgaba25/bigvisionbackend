from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_app_services(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.Web/sites/app-bigvision-portal",
            name="app-bigvision-portal",
            resource_type="app_services",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="eastus2",
            metadata={"plan": "asp-bigvision"},
            discovered_at=now,
        )
    ]
