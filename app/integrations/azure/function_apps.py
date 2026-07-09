from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_function_apps(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.Web/sites/func-bigvision-ingestor",
            name="func-bigvision-ingestor",
            resource_type="function_apps",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="eastus",
            metadata={"runtime": "python"},
            discovered_at=now,
        )
    ]
