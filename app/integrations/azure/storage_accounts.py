from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_storage_accounts(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.Storage/storageAccounts/stbigvisioncore",
            name="stbigvisioncore",
            resource_type="storage_accounts",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="eastus",
            metadata={"sku": "Standard_LRS"},
            discovered_at=now,
        )
    ]
