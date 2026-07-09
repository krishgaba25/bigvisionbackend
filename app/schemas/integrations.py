from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CloudProvider = Literal["azure", "gcp"]
IntegrationStatus = Literal["connected", "failed", "pending"]


class AzureIntegrationConnectRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    subscription_id: str = Field(min_length=1, max_length=128)
    client_id: str = Field(min_length=1, max_length=128)
    client_secret: str = Field(min_length=1, max_length=4096)


class AzureIntegrationTestRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    subscription_id: str = Field(min_length=1, max_length=128)
    client_id: str = Field(min_length=1, max_length=128)
    client_secret: str = Field(min_length=1, max_length=4096)


class GcpIntegrationConnectRequest(BaseModel):
    project_id: str = Field(min_length=1, max_length=128)
    client_id: str = Field(min_length=1, max_length=256)
    client_secret: str = Field(min_length=1, max_length=4096)


class GcpIntegrationTestRequest(BaseModel):
    project_id: str = Field(min_length=1, max_length=128)
    client_id: str = Field(min_length=1, max_length=256)
    client_secret: str = Field(min_length=1, max_length=4096)


class CloudIntegrationDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    provider: CloudProvider
    tenant_id: str
    subscription_id: str
    client_id: str
    client_secret: str
    status: IntegrationStatus
    last_connection: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CloudIntegrationResponse(BaseModel):
    id: str
    provider: CloudProvider
    tenant_id: str
    subscription_id: str
    client_id: str
    status: IntegrationStatus
    last_connection: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CloudIntegrationListResponse(BaseModel):
    items: list[CloudIntegrationResponse]


class IntegrationTestResponse(BaseModel):
    provider: CloudProvider
    success: bool
    message: str
    metadata: dict[str, Any] = Field(default_factory=dict)
