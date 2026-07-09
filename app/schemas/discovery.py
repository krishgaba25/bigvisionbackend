from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CloudProvider = Literal["azure", "gcp"]
ResourceType = Literal[
    "aks",
    "container_apps",
    "sql_servers",
    "virtual_machines",
    "function_apps",
    "key_vaults",
    "certificates",
    "app_services",
    "storage_accounts",
]


class DiscoveryScanRequest(BaseModel):
    provider: CloudProvider
    selected_resource_types: list[ResourceType] = Field(default_factory=list)


class DiscoveredResource(BaseModel):
    resource_id: str
    name: str
    resource_type: ResourceType
    provider: CloudProvider
    subscription: str
    resource_group: str
    region: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    status: Literal["discovered"] = "discovered"
    discovered_at: datetime


class DiscoveryScanResponse(BaseModel):
    provider: CloudProvider
    selected_resource_types: list[ResourceType]
    discovered_count: int
    resources: list[DiscoveredResource]


class DiscoveredResourceDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    resource_id: str
    name: str
    resource_type: ResourceType
    provider: CloudProvider
    subscription: str
    resource_group: str
    region: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    status: Literal["discovered"] = "discovered"
    discovered_at: datetime
