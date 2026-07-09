from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CheckType = Literal["ping", "ssl", "kubernetes", "sql", "logs"]
CheckStatus = Literal["healthy", "unhealthy", "unknown"]


class MonitoringCheckResult(BaseModel):
    check_type: CheckType
    status: CheckStatus
    latency_ms: float | None = None
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class MonitoringMetricDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    application_id: str
    resource_id: str
    check_type: CheckType
    status: CheckStatus
    latency_ms: float | None = None
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    recorded_at: datetime


class MonitoringStateDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    application_id: str
    resource_id: str
    check_type: CheckType
    status: CheckStatus
    latency_ms: float | None = None
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime
