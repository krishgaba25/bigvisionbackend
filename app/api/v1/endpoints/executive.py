from fastapi import APIRouter, Query

from app.services.ping_store import ping_store

router = APIRouter()


@router.get("/summary")
def executive_summary(env: str = Query("prod"), range: str = Query("24h")) -> dict:
    return ping_store.get_executive_summary(env=env, range_value=range)
