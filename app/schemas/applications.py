from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.discovery import CloudProvider, ResourceType

ApplicationStatus = Literal["active", "paused", "disabled"]


class ApplicationRegisterRequest(BaseModel):
    application_name: str = Field(min_length=1, max_length=200)
    resource_id: str = Field(min_length=1, max_length=1024)
    provider: CloudProvider
    resource_type: ResourceType
    cluster_name: str | None = Field(default=None, min_length=1, max_length=200)
    namespace: str | None = Field(default=None, min_length=1, max_length=120)
    url: str | None = Field(default=None, min_length=3, max_length=512)
    database: str | None = Field(default=None, min_length=1, max_length=200)
    monitoring_enabled: bool = False
    ping_enabled: bool = False
    ssl_enabled: bool = False
    logs_enabled: bool = False
    sql_enabled: bool = False
    kubernetes_enabled: bool = False
    status: ApplicationStatus = "active"


class ApplicationUpdateRequest(BaseModel):
    application_name: str | None = Field(default=None, min_length=1, max_length=200)
    cluster_name: str | None = Field(default=None, min_length=1, max_length=200)
    namespace: str | None = Field(default=None, min_length=1, max_length=120)
    url: str | None = Field(default=None, min_length=3, max_length=512)
    database: str | None = Field(default=None, min_length=1, max_length=200)
    monitoring_enabled: bool | None = None
    ping_enabled: bool | None = None
    ssl_enabled: bool | None = None
    logs_enabled: bool | None = None
    sql_enabled: bool | None = None
    kubernetes_enabled: bool | None = None
    status: ApplicationStatus | None = None


class ApplicationDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    application_name: str
    resource_id: str
    provider: CloudProvider
    resource_type: ResourceType
    cluster_name: str | None = None
    namespace: str | None = None
    url: str | None = None
    database: str | None = None
    monitoring_enabled: bool
    ping_enabled: bool
    ssl_enabled: bool
    logs_enabled: bool
    sql_enabled: bool
    kubernetes_enabled: bool
    status: ApplicationStatus
    created_at: datetime
    updated_at: datetime


class ApplicationResponse(BaseModel):
    id: str
    application_name: str
    resource_id: str
    provider: CloudProvider
    resource_type: ResourceType
    cluster_name: str | None = None
    namespace: str | None = None
    url: str | None = None
    database: str | None = None
    monitoring_enabled: bool
    ping_enabled: bool
    ssl_enabled: bool
    logs_enabled: bool
    sql_enabled: bool
    kubernetes_enabled: bool
    status: ApplicationStatus
    created_at: datetime
    updated_at: datetime


class ApplicationListResponse(BaseModel):
    items: list[ApplicationResponse]
