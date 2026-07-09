from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SettingsSection = Literal[
    "branding",
    "thresholds",
    "integrations",
    "reports",
    "diagnostics",
    "discovery",
    "monitors",
    "cert_monitor",
    "users",
    "auth",
    "gcp",
    "extended_view",
]


class SettingsSectionPatch(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)
    reason: str | None = None


class DiscoverySelectAllRequest(BaseModel):
    selected: bool


class DiscoveryToggleRequest(BaseModel):
    resource_name: str = Field(min_length=1)


class MonitorToggleMuteRequest(BaseModel):
    group_name: str = Field(min_length=1)
    item_name: str = Field(min_length=1)


class AddUserRequest(BaseModel):
    email: str = Field(min_length=3)
    role: Literal["admin", "viewer"] = "viewer"


class SmtpTestRequest(BaseModel):
    recipient: str | None = None
