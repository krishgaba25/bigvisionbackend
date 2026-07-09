from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import CurrentAdminUser
from app.schemas.auth import UserDocument
from app.schemas.discovery import DiscoveryScanRequest, DiscoveryScanResponse
from app.services.ping_store import now_iso, ping_store
from app.services.discovery_service import discovery_service

router = APIRouter()


@router.get("")
def discovery_overview(env: str = Query("all")) -> dict:
    probes = ping_store.list_all()
    relevant = [probe for probe in probes if env == "all" or str(probe.get("env", "prod")) == env]

    total_apps = len(relevant)
    instrumented = sum(1 for probe in relevant if str(probe.get("status", "unknown")) in {"healthy", "degraded", "unhealthy"})
    warnings: list[str] = []
    if total_apps == 0:
        warnings.append("No discovered resources for current filter")
    unknown_count = sum(1 for probe in relevant if str(probe.get("status", "unknown")) == "unknown")
    if unknown_count:
        warnings.append(f"{unknown_count} resources currently unknown")

    by_cloud: dict[str, int] = {}
    for probe in relevant:
        cloud = str(probe.get("hosting_cloud") or "unknown").lower()
        by_cloud[cloud] = by_cloud.get(cloud, 0) + 1

    azure_count = by_cloud.get("azure", 0)
    gcp_count = by_cloud.get("gcp", 0)
    other_count = total_apps - azure_count - gcp_count

    return {
        "env": env,
        "updated_at": now_iso(),
        "total_apps": total_apps,
        "instrumented": instrumented,
        "log_analytics_workspaces": 0,
        "app_insights_instances": 0,
        "static_web_apps": 0,
        "warnings": warnings,
        "capability_mix": {
            "full": instrumented,
            "metrics_only": 0,
            "logs_only": 0,
            "none": max(0, total_apps - instrumented),
        },
        "cloud_mix": {
            "azure": azure_count,
            "gcp": gcp_count,
            "other": max(0, other_count),
        },
    }


@router.post("/scan")
async def scan_resources(
    payload: DiscoveryScanRequest,
    current_user: UserDocument = CurrentAdminUser,
) -> DiscoveryScanResponse:
    return await discovery_service.scan(payload, actor_email=current_user.email)
