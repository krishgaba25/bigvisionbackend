from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_certificates(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.KeyVault/vaults/kv-bigvision-core/certificates/bigvision-api-cert",
            name="bigvision-api-cert",
            resource_type="certificates",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="eastus",
            metadata={"issuer": "DigiCert"},
            discovered_at=now,
        )
    ]
