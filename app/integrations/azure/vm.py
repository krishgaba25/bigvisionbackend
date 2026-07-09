from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_virtual_machines(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.Compute/virtualMachines/vm-bigvision-agent",
            name="vm-bigvision-agent",
            resource_type="virtual_machines",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="westus2",
            metadata={"size": "Standard_D2s_v5"},
            discovered_at=now,
        )
    ]
