from __future__ import annotations

from fastapi import HTTPException

from app.core.service_errors import ServiceError


def raise_http_from_service_error(exc: ServiceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
