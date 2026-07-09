from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.schemas.auth import UserDocument
from app.schemas.dashboard import DashboardResourcesResponse, DashboardSummaryResponse
from app.services.dashboard_service import dashboard_service

router = APIRouter()


@router.get("/resources")
async def dashboard_resources(_: UserDocument = CurrentUser) -> DashboardResourcesResponse:
    return await dashboard_service.get_resources()


@router.get("/summary")
async def dashboard_summary(_: UserDocument = CurrentUser) -> DashboardSummaryResponse:
    return await dashboard_service.get_summary()
