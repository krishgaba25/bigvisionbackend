from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


class Mailer:
    def _recipients(self) -> list[str]:
        return [email.strip() for email in settings.smtp_to_emails.split(",") if email.strip()]

    def _configured(self) -> bool:
        return bool(settings.smtp_host and settings.smtp_username and settings.smtp_password and self._recipients())

    def smtp_status(self) -> dict:
        recipients = self._recipients()
        return {
            "configured": self._configured(),
            "host": settings.smtp_host,
            "port": settings.smtp_port,
            "username": settings.smtp_username,
            "from_email": settings.smtp_from_email or settings.smtp_username,
            "recipients": recipients,
            "use_starttls": settings.smtp_use_starttls,
            "use_ssl": settings.smtp_use_ssl,
            "missing": [
                key
                for key, present in {
                    "SMTP_HOST": bool(settings.smtp_host),
                    "SMTP_USERNAME": bool(settings.smtp_username),
                    "SMTP_PASSWORD": bool(settings.smtp_password),
                    "SMTP_TO_EMAILS": bool(recipients),
                }.items()
                if not present
            ],
        }

    def _build_message(self, *, subject: str, body: str, recipients: list[str] | None = None) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email or settings.smtp_username
        msg["To"] = ", ".join(recipients or self._recipients())
        msg.set_content(body)
        return msg

    def _send(self, *, subject: str, body: str, recipients: list[str] | None = None) -> bool:
        if not self._configured():
            logger.warning("SMTP not fully configured. Skipping alert email delivery.")
            return False

        msg = self._build_message(subject=subject, body=body, recipients=recipients)

        try:
            if settings.smtp_use_ssl:
                with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                    server.login(settings.smtp_username, settings.smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                    if settings.smtp_use_starttls:
                        server.starttls()
                    server.login(settings.smtp_username, settings.smtp_password)
                    server.send_message(msg)
            return True
        except Exception as exc:  # pragma: no cover - depends on SMTP runtime
            logger.exception("Failed to send alert email: %s", exc)
            return False

    def send_test(self, recipient: str | None = None) -> bool:
        target_recipients = [recipient] if recipient else None
        subject = "[TEST][BIGvisions] SMTP configuration check"
        body = "This is a BIGvisions SMTP test email. If you received this, SMTP is configured correctly."
        return self._send(subject=subject, body=body, recipients=target_recipients)

    def send_critical(
        self,
        *,
        probe_name: str,
        target: str,
        error_type: str,
        error_detail: str,
        checked_at: str,
        status_code: int | None,
        latency_ms: int,
    ) -> bool:
        subject = f"[CRITICAL][BIGvisions] {probe_name} DOWN"
        body = (
            "BIGvisions detected a critical outage.\n\n"
            f"Probe: {probe_name}\n"
            f"Target: {target}\n"
            f"Checked At (UTC): {checked_at}\n"
            f"Error Type: {error_type}\n"
            f"Error Detail: {error_detail}\n"
            f"HTTP Status: {status_code if status_code is not None else 'n/a'}\n"
            f"Latency (ms): {latency_ms}\n"
        )
        return self._send(subject=subject, body=body)

    def send_recovery(
        self,
        *,
        probe_name: str,
        target: str,
        recovered_at: str,
        latency_ms: int,
    ) -> bool:
        subject = f"[RECOVERY][BIGvisions] {probe_name} UP"
        body = (
            "BIGvisions detected service recovery.\n\n"
            f"Probe: {probe_name}\n"
            f"Target: {target}\n"
            f"Recovered At (UTC): {recovered_at}\n"
            f"Latency (ms): {latency_ms}\n"
        )
        return self._send(subject=subject, body=body)

    def send_alert_notification(self, *, subject: str, body: str) -> bool:
        return self._send(subject=subject, body=body)


mailer = Mailer()
