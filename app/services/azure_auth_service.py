from __future__ import annotations

from azure.core.exceptions import AzureError
from azure.identity.aio import ClientSecretCredential

from app.core.config import settings


class AzureAuthService:
    async def validate_client_secret_credentials(
        self,
        *,
        tenant_id: str,
        client_id: str,
        client_secret: str,
    ) -> tuple[bool, str]:
        credential = ClientSecretCredential(
            tenant_id=tenant_id,
            client_id=client_id,
            client_secret=client_secret,
        )
        try:
            await credential.get_token(settings.azure_management_scope)
            return True, "Azure credentials validated successfully"
        except AzureError:
            return False, "Azure credential validation failed"
        finally:
            await credential.close()


azure_auth_service = AzureAuthService()
