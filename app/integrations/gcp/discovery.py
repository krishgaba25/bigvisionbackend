from __future__ import annotations

from app.schemas.discovery import DiscoveredResource, ResourceType


async def scan_resources(*, resource_type: ResourceType) -> list[DiscoveredResource]:
    _ = resource_type
    return []
