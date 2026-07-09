from __future__ import annotations

import logging
from typing import Any

from app.services.admin_audit_store import admin_audit_store

logger = logging.getLogger("app.admin_audit")


async def audit_admin_action(
    *,
    actor_email: str,
    action: str,
    target: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    await admin_audit_store.record_action(
        actor_email=actor_email,
        action=action,
        target=target,
        metadata=metadata,
    )
    logger.info(
        "admin_action actor=%s action=%s target=%s metadata=%s",
        actor_email,
        action,
        target,
        metadata or {},
    )
