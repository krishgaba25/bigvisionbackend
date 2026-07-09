from fastapi import APIRouter, Query

from app.services.ping_store import now_iso, ping_store

router = APIRouter()


@router.get("")
def sql_servers(
    env: str = Query("all"),
    q: str = Query(""),
    sort_by: str = Query("name"),
    sort_dir: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
) -> dict:
    dynamic_items: list[dict] = []
    for probe in ping_store.list_all():
        name = str(probe.get("name", ""))
        target = str(probe.get("target", ""))
        group = str(probe.get("app_group", ""))
        if not any(token in (name + " " + target + " " + group).lower() for token in ("sql", "database", "db", "mssql")):
            continue
        dynamic_items.append(
            {
                "name": name or target or "sql-monitor",
                "env": str(probe.get("env", "prod")),
                "status": "healthy" if probe.get("status") == "healthy" else "warning",
            }
        )

    # De-duplicate by name
    dedup: dict[str, dict] = {item["name"]: item for item in dynamic_items}
    items = list(dedup.values())

    filtered = [
        row
        for row in items
        if (env == "all" or row["env"] == env)
        and (q.lower() in row["name"].lower())
    ]
    if sort_by not in {"name", "env", "status"}:
        sort_by = "name"
    filtered.sort(key=lambda row: row[sort_by], reverse=sort_dir == "desc")
    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size
    paged = filtered[start:end]

    return {
        "env": env,
        "query": q,
        "updated_at": now_iso(),
        "total": total,
        "page": page,
        "page_size": page_size,
        "sort_by": sort_by,
        "sort_dir": sort_dir,
        "items": paged,
    }
