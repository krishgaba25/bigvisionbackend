from fastapi import APIRouter, Query

from app.services.ping_store import now_iso, ping_store

router = APIRouter()


@router.get("")
def function_apps(env: str = Query("all"), state: str = Query("all"), q: str = Query("")) -> dict:
    buckets: dict[str, dict] = {}
    counts = {"running": 0, "stopped": 0, "unknown": 0}

    for probe in ping_store.list_all():
        probe_name = str(probe.get("name", ""))
        probe_target = str(probe.get("target", ""))
        probe_group = str(probe.get("app_group", "Unassigned"))
        probe_env = str(probe.get("env", "prod"))
        probe_type = str(probe.get("probe_type", "")).lower()

        haystack = f"{probe_name} {probe_target} {probe_group}"
        looks_like_function = "function" in probe_type or "function" in haystack.lower() or "/api/" in probe_target.lower()
        if not looks_like_function:
            continue
        if env != "all" and probe_env != env:
            continue
        if q.lower() not in haystack.lower():
            continue

        probe_status = str(probe.get("status", "unknown"))
        app_state = "running" if probe_status == "healthy" else "stopped" if probe_status == "unhealthy" else "unknown"
        if state != "all" and app_state != state:
            continue

        counts[app_state] += 1

        bucket = buckets.setdefault(
            probe_group,
            {
                "business_unit": probe_group,
                "env": probe_env,
                "apps": [],
            },
        )
        bucket["apps"].append(
            {
                "name": probe_name or probe_target,
                "state": app_state,
                "type": "Function",
            }
        )

    groups = list(buckets.values())
    total = sum(len(group["apps"]) for group in groups)
    return {
        "env": env,
        "state": state,
        "query": q,
        "updated_at": now_iso(),
        "total": total,
        "running": counts["running"],
        "stopped": counts["stopped"],
        "unknown": counts["unknown"],
        "groups": groups,
    }
