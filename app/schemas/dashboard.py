from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.discovery import CloudProvider, ResourceType


class DashboardResourceItem(BaseModel):
    resource_id: str
    name: str
    provider: CloudProvider
    resource_type: ResourceType
    subscription: str
    resource_group: str
    region: str
    status: Literal["registered", "pending_registration"]
    discovered_at: datetime
    application_id: str | None = None
    application_name: str | None = None
    monitor_status: Literal["healthy", "unhealthy", "unknown"] = "unknown"
    checks: dict[str, Literal["healthy", "unhealthy", "unknown"]] = Field(default_factory=dict)


class DashboardResourcesResponse(BaseModel):
    total: int
    items: list[DashboardResourceItem]


class DashboardSummaryResponse(BaseModel):
    total_resources: int
    registered_applications: int
    discovered_resources: int
    healthy: int
    unhealthy: int
    pending_registration: int
