from __future__ import annotations

from app.schemas.alerts import AlertDocument
from app.services.mailer import mailer
from app.services.teams_notifier import teams_notifier


class AlertNotificationService:
    async def notify_opened(self, alert: AlertDocument) -> dict[str, bool]:
        title = f"[ALERT][{alert.severity.upper()}] {alert.title}"
        details_text = self._details_text(alert)

        email_ok = mailer.send_alert_notification(
            subject=title,
            body=(
                f"Alert opened for application {alert.application_id}.\n\n"
                f"Kind: {alert.kind}\n"
                f"Resource: {alert.resource_id}\n"
                f"Message: {alert.message}\n"
                f"Details: {details_text}\n"
            ),
        )
        teams_ok = await teams_notifier.send(
            title=title,
            text=alert.message,
            facts={
                "Application": alert.application_id,
                "Resource": alert.resource_id,
                "Kind": alert.kind,
                "Severity": alert.severity,
                "Status": alert.status,
            },
        )
        return {"email": email_ok, "teams": teams_ok}

    async def notify_resolved(self, alert: AlertDocument) -> dict[str, bool]:
        title = f"[RESOLVED] {alert.title}"
        email_ok = mailer.send_alert_notification(
            subject=title,
            body=(
                f"Alert resolved for application {alert.application_id}.\n\n"
                f"Kind: {alert.kind}\n"
                f"Resource: {alert.resource_id}\n"
                f"Message: {alert.message}\n"
            ),
        )
        teams_ok = await teams_notifier.send(
            title=title,
            text=alert.message,
            facts={
                "Application": alert.application_id,
                "Resource": alert.resource_id,
                "Kind": alert.kind,
                "Status": alert.status,
            },
        )
        return {"email": email_ok, "teams": teams_ok}

    @staticmethod
    def _details_text(alert: AlertDocument) -> str:
        if not alert.details:
            return "n/a"
        pairs = [f"{key}={value}" for key, value in alert.details.items()]
        return ", ".join(pairs)


alert_notification_service = AlertNotificationService()
