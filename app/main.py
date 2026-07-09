from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.services.alert_engine_service import alert_engine_service
from app.services.alert_store import alert_store
from app.services.admin_audit_store import admin_audit_store
from app.services.application_store import application_store
from app.services.cloud_integration_store import cloud_integration_store
from app.services.discovered_resource_store import discovered_resource_store
from app.services.monitoring_store import monitoring_store
from app.services.mongo import close_mongo, connect_mongo
from app.services.ping_store import ping_store
from app.services.user_store import user_store
from app.workers import monitor_scheduler

app = FastAPI(title=settings.app_name, version="0.1.0")

cors_origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz", tags=["infra"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok", "environment": settings.environment}


@app.on_event("startup")
async def startup() -> None:
    await connect_mongo()
    await user_store.ensure_indexes()
    await admin_audit_store.ensure_indexes()
    await cloud_integration_store.ensure_indexes()
    await discovered_resource_store.ensure_indexes()
    await application_store.ensure_indexes()
    await monitoring_store.ensure_indexes()
    await alert_store.ensure_indexes()
    await alert_engine_service.ensure_default_rules()
    ping_store.ensure_probe(
        name="LanguageVault Login",
        target=settings.monitor_languagevault_url,
        env="prod",
        interval_sec=settings.monitor_default_interval_sec,
        failures_before_alert=settings.monitor_default_failures_before_alert,
        timeout_ms=settings.monitor_default_timeout_ms,
        app_group="Language Vault",
    )
    monitor_scheduler.start()


@app.on_event("shutdown")
async def shutdown() -> None:
    await close_mongo()
    monitor_scheduler.stop()


app.include_router(api_router, prefix=settings.api_prefix)
