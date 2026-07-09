from fastapi import APIRouter, Query
from datetime import timedelta

from app.services.ping_store import now_iso, parse_iso, ping_store, utc_now

router = APIRouter()


@router.get("")
def certificates(
    env: str = Query("all"),
    status: str = Query("all"),
    q: str = Query(""),
    sort_by: str = Query("days_left"),
    sort_dir: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
) -> dict:
    dynamic_items: list[dict] = []
    now = utc_now()
    for probe in ping_store.list_all():
        target = str(probe.get("target", ""))
        if not target.startswith("https://"):
            continue

        host = target.replace("https://", "").split("/")[0]
        probe_status = str(probe.get("status", "unknown"))
        if probe_status == "healthy":
            days_left = 90
            cert_status = "active"
        elif probe_status == "degraded":
            days_left = 14
            cert_status = "warning"
        else:
            days_left = 7
            cert_status = "warning"

        last_checked = parse_iso(str(probe.get("last_checked_at")))
        if last_checked and now - last_checked > timedelta(hours=24):
            days_left = max(1, days_left - 3)

        dynamic_items.append(
            {
                "source": "TLS Endpoint",
                "name": host,
                "env": str(probe.get("env", "prod")),
                "cn": host,
                "issuer": "Unknown",
                "expires": (now + timedelta(days=days_left)).date().isoformat(),
                "days_left": days_left,
                "status": cert_status,
            }
        )

    # De-duplicate host names
    dedup: dict[str, dict] = {item["name"]: item for item in dynamic_items}
    items = list(dedup.values())

    filtered = [
        row
        for row in items
        if (env == "all" or row["env"] == env)
        and (status == "all" or row["status"] == status)
        and (q.lower() in row["name"].lower() or q.lower() in row["source"].lower())
    ]
    if sort_by not in {"source", "name", "env", "issuer", "expires", "days_left", "status"}:
        sort_by = "days_left"
    filtered.sort(key=lambda row: row[sort_by], reverse=sort_dir == "desc")

    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size
    paged = filtered[start:end]

    return {
        "env": env,
        "status": status,
        "query": q,
        "updated_at": now_iso(),
        "tracked": total,
        "page": page,
        "page_size": page_size,
        "sort_by": sort_by,
        "sort_dir": sort_dir,
        "items": paged,
    }
