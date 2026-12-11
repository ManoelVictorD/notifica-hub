"""Canal WhatsApp — provedor configurável por HTTP (B3/B10).

O provedor (URL + token) é configurado pelo OPERADOR em variável de ambiente.
Nunca vem do usuário da API: a URL do provedor não é entrada do chamador,
então não há SSRF por aqui (ver THREAT-MODEL.md). O corpo enviado é um JSON
com {to, message}; o provedor concreto (Z-API, Evolution API, Twilio etc.)
é adaptado pelo formato que ele espera — o padrão aqui é o formato genérico
{to, text} com Bearer token.

Timeout curto (A20) e resposta 2xx = sucesso; qualquer outro status é falha
com retentativa (nunca sucesso silencioso).
"""

from __future__ import annotations

import httpx

from ..config import Settings
from .base import PHONE_RE, Channel, SendResult

HTTP_TIMEOUT_SECONDS = 10


class WhatsAppChannel(Channel):
    name = "whatsapp"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self._client = client

    def configured(self) -> bool:
        return self.settings.whatsapp_configured

    @staticmethod
    def validate_recipient_static(recipient: str) -> str | None:
        if not recipient or len(recipient) > 16:
            return "telefone inválido (use o formato E.164, ex.: +5511999999999)"
        if not PHONE_RE.match(recipient):
            return "telefone inválido (use o formato E.164, ex.: +5511999999999)"
        return None

    def validate_recipient(self, recipient: str) -> str | None:
        return self.validate_recipient_static(recipient)

    def send(self, *, recipient: str, subject: str | None, body: str) -> SendResult:
        if not self.configured():
            return SendResult.failure(
                "canal WhatsApp não configurado (WHATSAPP_PROVIDER_URL/TOKEN)"
            )
        error = self.validate_recipient(recipient)
        if error:
            return SendResult.failure(error)
        payload: dict[str, str] = {"to": recipient, "text": body}
        if self.settings.whatsapp_instance:
            payload["instance"] = self.settings.whatsapp_instance
        headers = {"Authorization": f"Bearer {self.settings.whatsapp_token}"}
        try:
            client = self._client or httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)
            try:
                response = client.post(
                    self.settings.whatsapp_provider_url, json=payload, headers=headers
                )
            finally:
                if self._client is None:
                    client.close()
        except httpx.HTTPError:
            return SendResult.failure("falha de rede ao chamar o provedor WhatsApp")
        if 200 <= response.status_code < 300:
            try:
                data = response.json()
                provider_id = str(data.get("id") or data.get("messageId") or "") or None
            except ValueError:
                provider_id = None
            return SendResult.success(provider_id)
        return SendResult.failure(f"provedor WhatsApp respondeu HTTP {response.status_code}")
