from __future__ import annotations

from fastapi import status


class ServiceError(Exception):
    def __init__(self, detail: str, *, status_code: int, code: str) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.code = code


def bad_request(detail: str, *, code: str = "bad_request") -> ServiceError:
    return ServiceError(detail, status_code=status.HTTP_400_BAD_REQUEST, code=code)


def conflict(detail: str, *, code: str = "conflict") -> ServiceError:
    return ServiceError(detail, status_code=status.HTTP_409_CONFLICT, code=code)


def not_found(detail: str, *, code: str = "not_found") -> ServiceError:
    return ServiceError(detail, status_code=status.HTTP_404_NOT_FOUND, code=code)


def not_implemented(detail: str, *, code: str = "not_implemented") -> ServiceError:
    return ServiceError(detail, status_code=status.HTTP_501_NOT_IMPLEMENTED, code=code)
