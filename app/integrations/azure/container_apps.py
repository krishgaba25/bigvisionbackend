from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_container_apps(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.App/containerApps/ca-bigvision-api",
            name="ca-bigvision-api",
            resource_type="container_apps",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="eastus2",
            metadata={"environment": "prod"},
            discovered_at=now,
        )
    ]
