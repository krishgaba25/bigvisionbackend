from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.discovery import DiscoveredResource


async def scan_sql_servers(*, subscription_id: str) -> list[DiscoveredResource]:
    now = datetime.now(timezone.utc)
    return [
        DiscoveredResource(
            resource_id=f"/subscriptions/{subscription_id}/resourceGroups/rg-bigvision/providers/Microsoft.Sql/servers/sql-bigvision-core",
            name="sql-bigvision-core",
            resource_type="sql_servers",
            provider="azure",
            subscription=subscription_id,
            resource_group="rg-bigvision",
            region="centralus",
            metadata={"engine": "azure-sql"},
            discovered_at=now,
        )
    ]
