from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AlertKind = Literal[
    "ping_failure",
    "cpu_high",
    "memory_high",
    "node_down",
    "pod_crashloopbackoff",
    "certificate_expiry",
    "sql_down",
]
AlertSeverity = Literal["critical", "high", "medium", "low"]
AlertStatus = Literal["active", "acknowledged", "resolved"]
ThresholdComparator = Literal["gt", "gte", "lt", "lte", "eq", "neq"]
AlertHistoryEventType = Literal["created", "acknowledged", "resolved", "updated", "notified"]


class AlertRuleCreateRequest(BaseModel):
    kind: AlertKind
    name: str = Field(min_length=1, max_length=140)
    description: str | None = Field(default=None, max_length=500)
    enabled: bool = True
    severity: AlertSeverity = "high"
    threshold_value: float | None = None
    comparator: ThresholdComparator = "gte"
    consecutive_failures: int = Field(default=1, ge=1, le=20)


class AlertRuleUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=140)
    description: str | None = Field(default=None, max_length=500)
    enabled: bool | None = None
    severity: AlertSeverity | None = None
    threshold_value: float | None = None
    comparator: ThresholdComparator | None = None
    consecutive_failures: int | None = Field(default=None, ge=1, le=20)


class AlertRuleDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    kind: AlertKind
    name: str
    description: str | None = None
    enabled: bool
    severity: AlertSeverity
    threshold_value: float | None = None
    comparator: ThresholdComparator
    consecutive_failures: int
    created_at: datetime
    updated_at: datetime


class AlertRuleResponse(BaseModel):
    id: str
    kind: AlertKind
    name: str
    description: str | None = None
    enabled: bool
    severity: AlertSeverity
    threshold_value: float | None = None
    comparator: ThresholdComparator
    consecutive_failures: int
    created_at: datetime
    updated_at: datetime


class AlertRuleListResponse(BaseModel):
    total: int
    items: list[AlertRuleResponse]


class AlertDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    rule_id: str
    kind: AlertKind
    severity: AlertSeverity
    status: AlertStatus
    title: str
    message: str
    application_id: str
    resource_id: str
    details: dict = Field(default_factory=dict)
    first_seen_at: datetime
    last_seen_at: datetime
    acknowledged_at: datetime | None = None
    acknowledged_by: str | None = None
    resolved_at: datetime | None = None
    resolved_by: str | None = None


class AlertResponse(BaseModel):
    id: str
    rule_id: str
    kind: AlertKind
    severity: AlertSeverity
    status: AlertStatus
    title: str
    message: str
    application_id: str
    resource_id: str
    details: dict = Field(default_factory=dict)
    first_seen_at: datetime
    last_seen_at: datetime
    acknowledged_at: datetime | None = None
    acknowledged_by: str | None = None
    resolved_at: datetime | None = None
    resolved_by: str | None = None


class AlertListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[AlertResponse]


class AlertAcknowledgeRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class AlertResolveRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class AlertHistoryDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    alert_id: str
    event_type: AlertHistoryEventType
    actor: str
    message: str
    metadata: dict = Field(default_factory=dict)
    created_at: datetime


class AlertHistoryResponse(BaseModel):
    id: str
    alert_id: str
    event_type: AlertHistoryEventType
    actor: str
    message: str
    metadata: dict = Field(default_factory=dict)
    created_at: datetime


class AlertHistoryListResponse(BaseModel):
    total: int
    items: list[AlertHistoryResponse]


class AlertStatsResponse(BaseModel):
    active_total: int
    acknowledged_total: int
    resolved_last_24h: int
    by_kind: dict[str, int]
