from pydantic import BaseModel, Field
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse

from app.services.ping_store import ping_store
from app.workers import monitor_scheduler

router = APIRouter()


class ProbeCreate(BaseModel):
    name: str = Field(min_length=2)
    target: str = Field(min_length=3)
    env: str = "prod"
    interval_sec: int = Field(default=60, ge=5)
    expected_status: int = Field(default=200, ge=100, le=599)
    failures_before_alert: int = Field(default=2, ge=1)
    timeout_ms: int = Field(default=8000, ge=1000)
    app_group: str = "Unassigned"
    probe_type: str = "Public"
    latency_threshold_ms: int | None = Field(default=None, ge=1)
    environment_label: str = "prod"
    hosting_cloud: str = "Unknown"


class ProbeUpdate(BaseModel):
    name: str | None = None
    target: str | None = None
    env: str | None = None
    interval_sec: int | None = Field(default=None, ge=5)
    expected_status: int | None = Field(default=None, ge=100, le=599)
    failures_before_alert: int | None = Field(default=None, ge=1)
    timeout_ms: int | None = Field(default=None, ge=1000)
    app_group: str | None = None
    probe_type: str | None = None
    latency_threshold_ms: int | None = Field(default=None, ge=1)
    environment_label: str | None = None
    hosting_cloud: str | None = None


@router.get("/probes")
def probes(
    env: str = Query("all"),
    status: str = Query("all"),
    q: str = Query(""),
    sort_by: str = Query("name"),
    sort_dir: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
) -> dict:
    return ping_store.list(
        env=env,
        status=status,
        query=q,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.post("/probes")
def create_probe(payload: ProbeCreate) -> dict:
    item = ping_store.create(payload.model_dump())
    monitor_scheduler.reconcile_jobs()
    return item


@router.put("/probes/{probe_id}")
def update_probe(probe_id: str, payload: ProbeUpdate) -> dict:
    item = ping_store.update(probe_id, payload.model_dump(exclude_none=True))
    if item is None:
        raise HTTPException(status_code=404, detail="Probe not found")
    monitor_scheduler.reconcile_jobs()
    return item


@router.delete("/probes/{probe_id}")
def delete_probe(probe_id: str) -> dict:
    deleted = ping_store.delete(probe_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Probe not found")
    monitor_scheduler.reconcile_jobs()
    return {"deleted": True, "id": probe_id}


@router.post("/probes/{probe_id}/toggle-maintenance")
def toggle_maintenance(probe_id: str) -> dict:
    item = ping_store.toggle_maintenance(probe_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Probe not found")
    return item


@router.get("/probes/export.csv")
def export_probes_csv() -> PlainTextResponse:
    csv_content = ping_store.export_csv()
    response = PlainTextResponse(csv_content, media_type="text/csv")
    response.headers["Content-Disposition"] = 'attachment; filename="bigvisions-probes.csv"'
    return response


@router.post("/probes/import.csv")
async def import_probes_csv(file: UploadFile = File(...)) -> dict:
    content = await file.read()
    try:
        decoded = content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded") from exc
    created = ping_store.import_csv(decoded)
    monitor_scheduler.reconcile_jobs()
    return {"created": created}
