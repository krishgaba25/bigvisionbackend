from __future__ import annotations

from app.services.azure_auth_service import azure_auth_service


async def validate_azure_credentials(
    *, tenant_id: str, client_id: str, client_secret: str
) -> tuple[bool, str]:
    return await azure_auth_service.validate_client_secret_credentials(
        tenant_id=tenant_id,
        client_id=client_id,
        client_secret=client_secret,
    )
