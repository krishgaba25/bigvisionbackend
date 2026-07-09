from __future__ import annotations


async def validate_gcp_credentials(*, project_id: str, client_id: str, client_secret: str) -> tuple[bool, str]:
    _ = (project_id, client_id, client_secret)
    return False, "GCP integration is not implemented yet"
