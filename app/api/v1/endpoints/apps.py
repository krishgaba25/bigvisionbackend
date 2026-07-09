from fastapi import APIRouter, Query

from app.services.ping_store import now_iso, ping_store

router = APIRouter()


@router.get("")
def list_apps(env: str = Query("all"), health: str = Query("all"), q: str = Query("")) -> dict:
    probes = ping_store.list_all()
    groups: dict[str, dict] = {}
    for probe in probes:
        if env != "all" and probe.get("env") != env:
            continue
        group_name = str(probe.get("app_group") or "Unassigned")
        bucket = groups.setdefault(
            group_name,
            {
                "group": group_name,
                "label": probe.get("hosting_cloud", "Unknown"),
                "env": probe.get("env", "prod"),
                "healthy": 0,
                "degraded": 0,
                "unhealthy": 0,
                "summary": "",
            },
        )
        status = str(probe.get("status", "unknown"))
        if status == "healthy":
            bucket["healthy"] += 1
        elif status == "degraded":
            bucket["degraded"] += 1
        else:
            bucket["unhealthy"] += 1

    items = list(groups.values())
    for item in items:
        item["summary"] = (
            f"{item['healthy']} healthy, {item['degraded']} degraded, {item['unhealthy']} unhealthy"
        )

    if health == "healthy":
        filtered = [item for item in items if item["healthy"] > 0 and item["degraded"] == 0 and item["unhealthy"] == 0]
    elif health == "degraded":
        filtered = [item for item in items if item["degraded"] > 0]
    elif health == "unhealthy":
        filtered = [item for item in items if item["unhealthy"] > 0]
    else:
        filtered = items

    if q:
        needle = q.lower()
        filtered = [
            item
            for item in filtered
            if needle in item["group"].lower() or needle in item["summary"].lower() or needle in item["label"].lower()
        ]

    totals = {
        "healthy": sum(item["healthy"] for item in filtered),
        "degraded": sum(item["degraded"] for item in filtered),
        "unhealthy": sum(item["unhealthy"] for item in filtered),
    }
    return {
        "env": env,
        "health": health,
        "query": q,
        "updated_at": now_iso(),
        "total": len(filtered),
        "totals": totals,
        "items": filtered,
    }
