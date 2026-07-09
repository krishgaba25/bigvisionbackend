from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_key_vaults(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.KeyVault/vaults/kv-bigvision-core",
            name="kv-bigvision-core",
            resource_type="key_vaults",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="eastus",
            metadata={"vault_uri": "https://kv-bigvision-core.vault.azure.net/"},
            discovered_at=now,
        )
    ]
