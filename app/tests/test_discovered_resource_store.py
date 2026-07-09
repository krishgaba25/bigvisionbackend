from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from app.schemas.discovery import DiscoveredResource
from app.services.discovered_resource_store import discovered_resource_store


def test_discovered_resource_upsert_deduplicates_by_provider_subscription_resource_id() -> None:
    suffix = str(uuid4())
    resource_id = f"/subscriptions/sub-{suffix}/resourceGroups/rg/providers/Microsoft.Storage/storageAccounts/st{suffix[:8]}"

    first = DiscoveredResource(
        resource_id=resource_id,
        name="storage-a",
        resource_type="storage_accounts",
        provider="azure",
        subscription=f"sub-{suffix}",
        resource_group="rg-a",
        region="eastus",
        metadata={"sku": "Standard_LRS"},
        discovered_at=datetime.now(timezone.utc),
    )

    second = DiscoveredResource(
        resource_id=resource_id,
        name="storage-a-updated",
        resource_type="storage_accounts",
        provider="azure",
        subscription=f"sub-{suffix}",
        resource_group="rg-a",
        region="eastus2",
        metadata={"sku": "Standard_GRS"},
        discovered_at=datetime.now(timezone.utc),
    )

    asyncio.run(discovered_resource_store.upsert_many([first]))
    persisted = asyncio.run(discovered_resource_store.upsert_many([second]))

    matches = [
        item
        for item in persisted
        if item.provider == "azure" and item.subscription == f"sub-{suffix}" and item.resource_id == resource_id
    ]
    assert len(matches) == 1
    assert matches[0].name == "storage-a-updated"
    assert matches[0].region == "eastus2"
    assert matches[0].metadata["sku"] == "Standard_GRS"


def test_discovered_resource_upsert_keeps_status_discovered() -> None:
    suffix = str(uuid4())
    item = DiscoveredResource(
        resource_id=f"/subscriptions/sub-{suffix}/resourceGroups/rg/providers/Microsoft.Web/sites/app-{suffix[:8]}",
        name="app-x",
        resource_type="app_services",
        provider="azure",
        subscription=f"sub-{suffix}",
        resource_group="rg-b",
        region="westus2",
        metadata={"plan": "p1v3"},
        discovered_at=datetime.now(timezone.utc),
    )

    persisted = asyncio.run(discovered_resource_store.upsert_many([item]))
    match = next(
        rec
        for rec in persisted
        if rec.provider == "azure" and rec.subscription == f"sub-{suffix}" and rec.resource_id == item.resource_id
    )
    assert match.status == "discovered"
