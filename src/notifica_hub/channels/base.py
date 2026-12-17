"""Canais de envio — interface comum e validação de destinatário (A9/B10).

Cada canal valida o destinatário ANTES de tentar enviar e devolve um erro
estruturado em vez de exceção. O canal nunca recebe segredo em log (A11) e
nunca executa nada vindo do conteúdo da mensagem.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

EMAIL_RE = re.compile(
    r"^[A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,}$"
)
# E.164: + seguido de 8 a 15 dígitos, o primeiro diferente de zero.
PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")
# Telegram: chat_id numérico (ex.: 123456789 ou -1001234567890) ou @usuario.
TELEGRAM_CHAT_RE = re.compile(r"^(-?\d{6,20}|@[A-Za-z0-9_]{5,32})$")


@dataclass
class SendResult:
    """Resultado de uma tentativa de envio por um canal."""

    ok: bool
    provider_message_id: str | None = None
    error: str | None = None

    @classmethod
    def success(cls, provider_message_id: str | None = None) -> SendResult:
        return cls(ok=True, provider_message_id=provider_message_id)

    @classmethod
    def failure(cls, error: str) -> SendResult:
        return cls(ok=False, error=error)


class Channel:
    """Contrato de um canal. `send` nunca levanta exceção — devolve SendResult."""

    name: str = "base"

    def configured(self) -> bool:
        raise NotImplementedError

    def validate_recipient(self, recipient: str) -> str | None:
        """Retorna a mensagem de erro se o destinatário for inválido, ou None."""
        raise NotImplementedError

    @staticmethod
    def validate_recipient_static(recipient: str) -> str | None:
        """Validação de formato sem instância (contrato dos canais concretos)."""
        raise NotImplementedError

    def send(self, *, recipient: str, subject: str | None, body: str) -> SendResult:
        raise NotImplementedError


def validate_recipient_for_channel(channel: str, recipient: str) -> str | None:
    """Validação de formato por canal (A9) — usada na API antes de enfileirar."""
    from .email import EmailChannel
    from .telegram import TelegramChannel
    from .whatsapp import WhatsAppChannel

    channels: dict[str, type[Channel]] = {
        "email": EmailChannel,
        "whatsapp": WhatsAppChannel,
        "telegram": TelegramChannel,
    }
    cls = channels[channel]
    return cls.validate_recipient_static(recipient)
