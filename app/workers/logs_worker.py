from __future__ import annotations

import logging

from app.services.application_store import application_store
from app.services.monitoring_checks import run_logs_check
from app.services.monitoring_store import monitoring_store

logger = logging.getLogger(__name__)


async def run_once() -> dict[str, int]:
    applications = await application_store.list_applications()
    eligible = [app for app in applications if app.logs_enabled]
    for app in eligible:
        result = await run_logs_check(app)
        await monitoring_store.record_result(
            application_id=app.id,
            resource_id=app.resource_id,
            result=result,
        )
    logger.info("Logs worker processed %d applications (%d logs-enabled)", len(applications), len(eligible))
    return {"total_applications": len(applications), "eligible_applications": len(eligible)}
