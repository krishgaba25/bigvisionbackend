from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock
from unittest.mock import patch

from azure.core.exceptions import AzureError

from app.services.azure_auth_service import azure_auth_service


def test_validate_client_secret_credentials_success() -> None:
    credential_instance = AsyncMock()
    credential_instance.get_token = AsyncMock(return_value=object())
    credential_instance.close = AsyncMock(return_value=None)

    with patch(
        "app.services.azure_auth_service.ClientSecretCredential",
        return_value=credential_instance,
    ):
        success, message = asyncio.run(
            azure_auth_service.validate_client_secret_credentials(
                tenant_id="tenant",
                client_id="client",
                client_secret="secret",
            )
        )

    assert success is True
    assert message == "Azure credentials validated successfully"
    credential_instance.get_token.assert_awaited_once()
    credential_instance.close.assert_awaited_once()


def test_validate_client_secret_credentials_failure() -> None:
    credential_instance = AsyncMock()
    credential_instance.get_token = AsyncMock(side_effect=AzureError("bad credentials"))
    credential_instance.close = AsyncMock(return_value=None)

    with patch(
        "app.services.azure_auth_service.ClientSecretCredential",
        return_value=credential_instance,
    ):
        success, message = asyncio.run(
            azure_auth_service.validate_client_secret_credentials(
                tenant_id="tenant",
                client_id="client",
                client_secret="secret",
            )
        )

    assert success is False
    assert message == "Azure credential validation failed"
    credential_instance.get_token.assert_awaited_once()
    credential_instance.close.assert_awaited_once()
