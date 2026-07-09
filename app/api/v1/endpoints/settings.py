from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.schemas.settings import (
    AddUserRequest,
    DiscoverySelectAllRequest,
    DiscoveryToggleRequest,
    MonitorToggleMuteRequest,
    SmtpTestRequest,
    SettingsSection,
    SettingsSectionPatch,
)
from app.services.mailer import mailer
from app.services.settings_store import settings_store

router = APIRouter()


@router.get("")
def get_settings() -> dict[str, dict[str, Any]]:
    return settings_store.get_all()


@router.patch("/{section}")
def patch_settings_section(section: SettingsSection, payload: SettingsSectionPatch) -> dict[str, Any]:
    data = dict(payload.data)
    if payload.reason is not None:
        data["reason"] = payload.reason
    updated = settings_store.update_section(section, data)
    return {"section": section, "data": updated}


@router.post("/diagnostics/run-checks")
def run_diagnostics_checks() -> dict[str, bool]:
    return settings_store.run_diagnostics_checks()


@router.post("/discovery/select-all")
def discovery_select_all(payload: DiscoverySelectAllRequest) -> dict[str, bool]:
    settings_store.discovery_select_all(payload.selected)
    return {"ok": True}


@router.post("/discovery/toggle")
def discovery_toggle(payload: DiscoveryToggleRequest) -> dict[str, bool]:
    changed = settings_store.discovery_toggle(payload.resource_name)
    if not changed:
        raise HTTPException(status_code=404, detail="Resource type not found")
    return {"ok": True}


@router.post("/discovery/scan")
def discovery_scan() -> dict[str, str]:
    result = settings_store.discovery_scan()
    return {"message": result}


@router.post("/monitors/toggle-mute")
def toggle_monitor_mute(payload: MonitorToggleMuteRequest) -> dict[str, bool]:
    changed = settings_store.toggle_monitor_mute(payload.group_name, payload.item_name)
    if not changed:
        raise HTTPException(status_code=404, detail="Monitor item not found")
    return {"ok": True}


@router.post("/users/add")
def add_user(payload: AddUserRequest) -> dict[str, Any]:
    user = settings_store.add_user(payload.email, payload.role)
    return {"ok": True, "user": user}


@router.post("/extended-view/test-connection")
def test_extended_view_connection() -> dict[str, str]:
    return {"message": "Connection test simulated successfully."}


@router.get("/smtp/status")
def smtp_status() -> dict[str, Any]:
    return mailer.smtp_status()


@router.post("/smtp/test")
def smtp_test(payload: SmtpTestRequest) -> dict[str, Any]:
    sent = mailer.send_test(payload.recipient)
    return {
        "sent": sent,
        "recipient": payload.recipient or None,
        "status": mailer.smtp_status(),
    }
