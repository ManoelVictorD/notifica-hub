"""Canal e-mail — SMTP com STARTTLS (B3), timeout curto (A20).

Sem SMTP configurado, o canal informa "não configurado" e a mensagem falha
com erro claro — nunca é descartada em silêncio (A10).
"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from ..config import Settings
from .base import EMAIL_RE, Channel, SendResult

SMTP_TIMEOUT_SECONDS = 10


class EmailChannel(Channel):
    name = "email"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def configured(self) -> bool:
        return self.settings.email_configured

    @staticmethod
    def validate_recipient_static(recipient: str) -> str | None:
        if not recipient or len(recipient) > 254:
            return "e-mail inválido"
        if not EMAIL_RE.match(recipient):
            return "e-mail inválido"
        return None

    def validate_recipient(self, recipient: str) -> str | None:
        return self.validate_recipient_static(recipient)

    def send(self, *, recipient: str, subject: str | None, body: str) -> SendResult:
        if not self.configured():
            return SendResult.failure("canal e-mail não configurado (SMTP_HOST/SMTP_FROM)")
        error = self.validate_recipient(recipient)
        if error:
            return SendResult.failure(error)
        if subject and ("\r" in subject or "\n" in subject):
            return SendResult.failure("assunto com quebra de linha recusado")
        message = EmailMessage()
        try:
            message["From"] = self.settings.smtp_from
            message["To"] = recipient
            message["Subject"] = subject or "(sem assunto)"
            message.set_content(body)
        except (ValueError, TypeError) as exc:
            return SendResult.failure(
                f"mensagem inválida ({type(exc).__name__})"
            )
        try:
            if self.settings.smtp_tls:
                server = smtplib.SMTP(
                    self.settings.smtp_host, self.settings.smtp_port, timeout=SMTP_TIMEOUT_SECONDS
                )
                server.starttls()
            else:
                server = smtplib.SMTP(
                    self.settings.smtp_host, self.settings.smtp_port, timeout=SMTP_TIMEOUT_SECONDS
                )
            try:
                if self.settings.smtp_user:
                    server.login(self.settings.smtp_user, self.settings.smtp_password)
                server.send_message(message)
            finally:
                server.quit()
        except (smtplib.SMTPException, OSError) as exc:
            # Sem detalhe interno na mensagem de erro (A8): só a classe do erro.
            return SendResult.failure(f"falha no envio SMTP ({type(exc).__name__})")
        return SendResult.success()
