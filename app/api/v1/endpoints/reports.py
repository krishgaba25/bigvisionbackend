from fastapi import APIRouter, Query

from app.services.ping_store import ping_store

router = APIRouter()


@router.get("/uptime")
def uptime_report(
    period: str = Query("daily"),
    env: str = Query("prod"),
    date: str = Query("2026-07-03"),
    sort_by: str = Query("uptime"),
    sort_dir: str = Query("asc"),
) -> dict:
    return ping_store.get_uptime_report(
        period=period,
        env=env,
        date=date,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
