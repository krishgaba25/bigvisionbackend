from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class TeamsNotifier:
    async def send(self, *, title: str, text: str, facts: dict[str, str]) -> bool:
        if not settings.teams_webhook_url:
            logger.warning("Teams webhook is not configured. Skipping Teams notification.")
            return False

        payload = {
            "@type": "MessageCard",
            "@context": "https://schema.org/extensions",
            "summary": title,
            "themeColor": "E81123",
            "title": title,
            "text": text,
            "sections": [
                {
                    "facts": [{"name": key, "value": value} for key, value in facts.items()],
                    "markdown": True,
                }
            ],
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(settings.teams_webhook_url, json=payload)
            return response.status_code < 300
        except Exception as exc:  # pragma: no cover - network path
            logger.exception("Failed to send Teams notification: %s", exc)
            return False


teams_notifier = TeamsNotifier()
