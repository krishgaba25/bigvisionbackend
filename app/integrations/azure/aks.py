from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_aks(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.ContainerService/managedClusters/aks-bigvision-main",
            name="aks-bigvision-main",
            resource_type="aks",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="eastus",
            metadata={"kubernetes_version": "1.29"},
            discovered_at=now,
        )
    ]
