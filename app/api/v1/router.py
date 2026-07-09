from fastapi import APIRouter, Depends

from app.api.deps import get_current_user

from app.api.v1.endpoints import (
    alerts,
    applications,
    apps,
    auth,
    certs,
    dashboard,
    discovery,
    executive,
    functions,
    integrations,
    k8s,
    mongo,
    ping,
    reports,
    rum,
    settings,
    sql,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
protected_dependencies = [Depends(get_current_user)]
api_router.include_router(applications.router, prefix="/applications", tags=["applications"], dependencies=protected_dependencies)
api_router.include_router(executive.router, prefix="/executive", tags=["executive"], dependencies=protected_dependencies)
api_router.include_router(apps.router, prefix="/apps", tags=["apps"], dependencies=protected_dependencies)
api_router.include_router(functions.router, prefix="/functions", tags=["functions"], dependencies=protected_dependencies)
api_router.include_router(sql.router, prefix="/sql", tags=["sql"], dependencies=protected_dependencies)
api_router.include_router(k8s.router, prefix="/k8s", tags=["kubernetes"], dependencies=protected_dependencies)
api_router.include_router(alerts.router, prefix="/alerts", tags=["alerts"], dependencies=protected_dependencies)
api_router.include_router(ping.router, prefix="/ping", tags=["ping"], dependencies=protected_dependencies)
api_router.include_router(certs.router, prefix="/certificates", tags=["certificates"], dependencies=protected_dependencies)
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"], dependencies=protected_dependencies)
api_router.include_router(integrations.router, prefix="/integrations", tags=["integrations"], dependencies=protected_dependencies)
api_router.include_router(discovery.router, prefix="/discovery", tags=["discovery"], dependencies=protected_dependencies)
api_router.include_router(reports.router, prefix="/reports", tags=["reports"], dependencies=protected_dependencies)
api_router.include_router(rum.router, prefix="/rum", tags=["rum"], dependencies=protected_dependencies)
api_router.include_router(settings.router, prefix="/settings", tags=["settings"], dependencies=protected_dependencies)
api_router.include_router(mongo.router, prefix="/mongo", tags=["mongo"], dependencies=protected_dependencies)
