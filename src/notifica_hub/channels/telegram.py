"""Canal Telegram — Bot API oficial via HTTPS (B3).

O token do bot é do operador (variável de ambiente). O chat_id vem do chamador
da API, mas é só um identificador — nunca uma URL — então não há SSRF.
Timeout curto (A20); erro da API do Telegram vira falha com retentativa.
"""

from __future__ import annotations

import httpx

from ..config import Settings
from .base import TELEGRAM_CHAT_RE, Channel, SendResult

HTTP_TIMEOUT_SECONDS = 10
TELEGRAM_API_BASE = "https://api.telegram.org"


class TelegramChannel(Channel):
    name = "telegram"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self._client = client

    def configured(self) -> bool:
        return self.settings.telegram_configured

    @staticmethod
    def validate_recipient_static(recipient: str) -> str | None:
        if not recipient or len(recipient) > 33:
            return "chat_id do Telegram inválido (número ou @usuario)"
        if not TELEGRAM_CHAT_RE.match(recipient):
            return "chat_id do Telegram inválido (número ou @usuario)"
        return None

    def validate_recipient(self, recipient: str) -> str | None:
        return self.validate_recipient_static(recipient)

    def send(self, *, recipient: str, subject: str | None, body: str) -> SendResult:
        if not self.configured():
            return SendResult.failure("canal Telegram não configurado (TELEGRAM_BOT_TOKEN)")
        error = self.validate_recipient(recipient)
        if error:
            return SendResult.failure(error)
        url = f"{TELEGRAM_API_BASE}/bot{self.settings.telegram_bot_token}/sendMessage"
        payload = {"chat_id": recipient, "text": body}
        try:
            client = self._client or httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)
            try:
                response = client.post(url, json=payload)
            finally:
                if self._client is None:
                    client.close()
        except httpx.HTTPError:
            return SendResult.failure("falha de rede ao chamar a API do Telegram")
        if response.status_code == 200:
            try:
                data = response.json()
                result = data.get("result") or {}
                provider_id = str(result.get("message_id") or "") or None
            except ValueError:
                provider_id = None
            return SendResult.success(provider_id)
        return SendResult.failure(f"API do Telegram respondeu HTTP {response.status_code}")
