from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import CurrentAdminUser
from app.api.error_handlers import raise_http_from_service_error
from app.core.service_errors import ServiceError
from app.schemas.alerts import (
    AlertAcknowledgeRequest,
    AlertHistoryListResponse,
    AlertListResponse,
    AlertResolveRequest,
    AlertResponse,
    AlertRuleCreateRequest,
    AlertRuleListResponse,
    AlertRuleResponse,
    AlertRuleUpdateRequest,
    AlertStatsResponse,
)
from app.schemas.auth import UserDocument
from app.services.alert_engine_service import alert_engine_service

router = APIRouter()


@router.get("")
async def list_alerts(
    status: str = Query("active"),
    severity: str = Query("all"),
    kind: str = Query("all"),
    q: str = Query(""),
    sort_by: str = Query("last_seen_at"),
    sort_dir: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
) -> AlertListResponse:
    return await alert_engine_service.list_alerts(
        status=status,
        severity=severity,
        kind=kind,
        query=q,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/stats")
async def get_alert_stats() -> AlertStatsResponse:
    return await alert_engine_service.stats()


@router.get("/rules")
async def list_rules() -> AlertRuleListResponse:
    return await alert_engine_service.list_rules()


@router.post("/rules", status_code=status.HTTP_201_CREATED)
async def create_or_update_rule(
    payload: AlertRuleCreateRequest,
    _: UserDocument = CurrentAdminUser,
) -> AlertRuleResponse:
    try:
        return await alert_engine_service.create_or_update_rule(payload)
    except ServiceError as exc:
        raise_http_from_service_error(exc)


@router.patch("/rules/{rule_id}")
async def update_rule(
    rule_id: str,
    payload: AlertRuleUpdateRequest,
    _: UserDocument = CurrentAdminUser,
) -> AlertRuleResponse:
    try:
        return await alert_engine_service.update_rule(rule_id, payload)
    except ServiceError as exc:
        raise_http_from_service_error(exc)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rule(rule_id: str, _: UserDocument = CurrentAdminUser) -> Response:
    deleted = await alert_engine_service.delete_rule(rule_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert rule not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{alert_id}")
async def get_alert(alert_id: str) -> AlertResponse:
    try:
        return await alert_engine_service.get_alert(alert_id)
    except ServiceError as exc:
        raise_http_from_service_error(exc)


@router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id: str,
    payload: AlertAcknowledgeRequest,
    current_user: UserDocument = CurrentAdminUser,
) -> AlertResponse:
    try:
        return await alert_engine_service.acknowledge_alert(alert_id, current_user.email, payload)
    except ServiceError as exc:
        raise_http_from_service_error(exc)


@router.post("/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    payload: AlertResolveRequest,
    current_user: UserDocument = CurrentAdminUser,
) -> AlertResponse:
    try:
        return await alert_engine_service.resolve_alert(alert_id, current_user.email, payload)
    except ServiceError as exc:
        raise_http_from_service_error(exc)


@router.get("/{alert_id}/history")
async def get_alert_history(alert_id: str) -> AlertHistoryListResponse:
    try:
        items = await alert_engine_service.get_alert_history(alert_id)
    except ServiceError as exc:
        raise_http_from_service_error(exc)
    return AlertHistoryListResponse(total=len(items), items=items)
