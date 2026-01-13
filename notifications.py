"""
Sistema de notificacions per a GICAR Login Tester.

Aquest mòdul proporciona una arquitectura extensible per enviar notificacions
a través de diferents canals (email, Teams, Slack, etc.).
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path
from typing import Protocol, List, Dict, Any

from loguru import logger

from settings_manager import settings_manager
from playwright_automation import LoginTestResult


class NotificationProvider(Protocol):
    """Interfície que han de complir tots els proveïdors de notificacions."""

    def send_summary(
        self,
        results: List[LoginTestResult],
        report_files: Dict[str, str],
        run_metadata: Dict[str, Any],
    ) -> bool:
        """
        Envia un resum dels resultats.

        Args:
            results: Llista amb els objectes de resultats dels tests.
            report_files: Diccionari amb les rutes als fitxers de report generats.
            run_metadata: Diccionari amb metadades de l'execució.

        Returns:
            True si la notificació s'ha enviat amb èxit, False altrament.
        """
        ...


class EmailNotificationProvider:
    """Proveïdor per enviar notificacions per correu electrònic."""

    def send_summary(
        self,
        results: List[LoginTestResult],
        report_files: Dict[str, str],
        run_metadata: Dict[str, Any],
    ) -> bool:
        settings = settings_manager.get_settings()
        smtp_cfg = settings.email.smtp

        if not all([smtp_cfg.host, smtp_cfg.sender_email, smtp_cfg.recipient_list]):
            logger.warning("Configuració SMTP incompleta. No es pot enviar l'email.")
            return False

        subject, body_html = self._format_email_content(results, run_metadata)

        msg = MIMEMultipart()
        msg["From"] = smtp_cfg.sender_email
        msg["To"] = ", ".join(smtp_cfg.recipient_list)
        msg["Subject"] = subject
        msg.attach(MIMEText(body_html, "html"))

        # Adjuntar fitxers de report
        for report_type, file_path_str in report_files.items():
            file_path = Path(file_path_str)
            if file_path.exists():
                with open(file_path, "rb") as attachment:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(attachment.read())
                encoders.encode_base64(part)
                part.add_header(
                    "Content-Disposition",
                    f"attachment; filename= {file_path.name}",
                )
                msg.attach(part)
                logger.info(f"Adjuntant report '{file_path.name}' a l'email.")

        try:
            with smtplib.SMTP(smtp_cfg.host, smtp_cfg.port) as server:
                if smtp_cfg.use_tls:
                    server.starttls()
                if smtp_cfg.user and smtp_cfg.password:
                    server.login(smtp_cfg.user, smtp_cfg.password)
                server.send_message(msg)
                logger.success("Email de notificació enviat correctament.")
                return True
        except Exception as e:
            logger.error(f"No s'ha pogut enviar l'email de notificació: {e}")
            return False

    def _format_email_content(
        self, results: List[LoginTestResult], run_metadata: Dict[str, Any]
    ) -> tuple[str, str]:
        """Genera el títol i el cos HTML per a l'email."""
        ok_count = sum(1 for r in results if r.login_status == "OK")
        nok_count = sum(1 for r in results if r.login_status == "NOK")
        skipped_count = sum(1 for r in results if r.login_status == "SKIPPED")
        total = len(results)

        status_emoji = "✅" if nok_count == 0 else "❌"
        subject = f"{status_emoji} Resultats Proves GICAR: {ok_count} OK, {nok_count} NOK, {skipped_count} Omesos"

        env_name = settings_manager.get_settings().environment_display_name

        body = f"""
        <html>
        <head><style>body {{ font-family: sans-serif; }} table {{ border-collapse: collapse; }} th, td {{ padding: 8px; border: 1px solid #ddd; }}</style></head>
        <body>
            <h2>{status_emoji} Resum d'Execució de Proves GICAR</h2>
            <p><b>Entorn:</b> {env_name}</p>
            <p><b>Data:</b> {run_metadata.get('end_time', 'N/A')}</p>
            <hr>
            <h3>Resultats Globals</h3>
            <ul>
                <li><b style="color:green;">Tests OK:</b> {ok_count}</li>
                <li><b style="color:red;">Tests NOK:</b> {nok_count}</li>
                <li><b style="color:orange;">Tests Omesos:</b> {skipped_count}</li>
                <li><b>Total:</b> {total}</li>
            </ul>
            <p>Els informes complets (PDF i Excel) es troben adjunts a aquest correu.</p>
        </body>
        </html>
        """
        return subject, body


class NotificationManager:
    """Orquestra l'enviament de notificacions segons la configuració."""

    def __init__(self):
        self.settings = settings_manager.get_settings()
        self.providers: Dict[str, NotificationProvider] = {
            "email": EmailNotificationProvider()
        }

    def send_notification(self, *args, **kwargs):
        if not self.settings.notifications.enabled:
            return

        provider_name = self.settings.notifications.provider
        provider = self.providers.get(provider_name)

        if provider:
            logger.info(f"Enviant notificació a través de '{provider_name}'...")
            provider.send_summary(*args, **kwargs)
        else:
            logger.warning(f"El proveïdor de notificacions '{provider_name}' no és vàlid o no està implementat.")