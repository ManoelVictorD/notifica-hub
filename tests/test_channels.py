"""Testes dos canais — SMTP real (falso) e HTTP (MockTransport)."""

from __future__ import annotations

from urllib.parse import urlparse

import httpx
import pytest

from notifica_hub.channels.email import EmailChannel
from notifica_hub.channels.telegram import TelegramChannel
from notifica_hub.channels.whatsapp import WhatsAppChannel
from notifica_hub.config import Settings


class FakeSMTP:
    """SMTP falso que registra o que foi enviado (e pode falhar)."""

    instances: list[FakeSMTP] = []
    fail: bool = False

    def __init__(self, *args, **kwargs):
        self.tls_started = False
        self.logged_in = False
        self.sent: list = []
        FakeSMTP.instances.append(self)

    def starttls(self):
        self.tls_started = True

    def login(self, user, password):
        self.logged_in = True

    def send_message(self, message):
        if FakeSMTP.fail:
            import smtplib

            raise smtplib.SMTPException("falha simulada")
        self.sent.append(message)

    def quit(self):
        pass


def _settings(**overrides):
    values = {
        "NOTIFICA_API_KEY": "chave-de-teste-1234567890",
        "SMTP_HOST": "smtp.exemplo.com",
        "SMTP_FROM": "remetente@exemplo.com",
        "SMTP_USER": "usuario",
        "SMTP_PASSWORD": "senha",
        "WHATSAPP_PROVIDER_URL": "https://provedor.exemplo.com/enviar",
        "WHATSAPP_TOKEN": "token",
        "TELEGRAM_BOT_TOKEN": "123456:token",
    }
    values.update(overrides)
    return Settings(**values)


def test_email_envia_com_tls_e_login(monkeypatch):
    monkeypatch.setattr("notifica_hub.channels.email.smtplib.SMTP", FakeSMTP)
    FakeSMTP.instances.clear()
    FakeSMTP.fail = False
    channel = EmailChannel(_settings())
    result = channel.send(recipient="a@b.com", subject="Oi", body="corpo")
    assert result.ok is True
    server = FakeSMTP.instances[-1]
    assert server.tls_started is True
    assert server.logged_in is True
    assert server.sent[0]["To"] == "a@b.com"
    assert server.sent[0]["Subject"] == "Oi"


def test_email_falha_smtp_vira_resultado_nao_excecao(monkeypatch):
    monkeypatch.setattr("notifica_hub.channels.email.smtplib.SMTP", FakeSMTP)
    FakeSMTP.instances.clear()
    FakeSMTP.fail = True
    channel = EmailChannel(_settings())
    result = channel.send(recipient="a@b.com", subject="Oi", body="corpo")
    assert result.ok is False
    assert "SMTP" in (result.error or "")


def test_email_sem_configuracao_falha_com_mensagem_clara():
    channel = EmailChannel(_settings(SMTP_HOST="", SMTP_FROM=""))
    result = channel.send(recipient="a@b.com", subject="Oi", body="corpo")
    assert result.ok is False
    assert "não configurado" in (result.error or "")


def test_whatsapp_sucesso_e_falhas():
    def ok(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer token"
        return httpx.Response(200, json={"id": "wamid-1"})

    client = httpx.Client(transport=httpx.MockTransport(ok))
    channel = WhatsAppChannel(_settings(), client=client)
    result = channel.send(recipient="+5511999999999", subject=None, body="oi")
    assert result.ok is True
    assert result.provider_message_id == "wamid-1"

    def erro(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={})

    channel500 = WhatsAppChannel(
        _settings(), client=httpx.Client(transport=httpx.MockTransport(erro))
    )
    assert channel500.send(recipient="+5511999999999", subject=None, body="oi").ok is False

    def rede(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    channel_rede = WhatsAppChannel(
        _settings(), client=httpx.Client(transport=httpx.MockTransport(rede))
    )
    result = channel_rede.send(recipient="+5511999999999", subject=None, body="oi")
    assert result.ok is False


def test_telegram_sucesso_e_falhas():
    def ok(request: httpx.Request) -> httpx.Response:
        # O host tem que ser EXATAMENTE api.telegram.org: checar substring
        # aceitaria api.telegram.org.evil.com (CodeQL
        # py/incomplete-url-substring-sanitization, alerta #2, corrigido
        # em 11/12/2026).
        assert urlparse(str(request.url)).hostname == "api.telegram.org"
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 42}})

    channel = TelegramChannel(_settings(), client=httpx.Client(transport=httpx.MockTransport(ok)))
    result = channel.send(recipient="123456789", subject=None, body="oi")
    assert result.ok is True
    assert result.provider_message_id == "42"

    def proibido(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"ok": False})

    channel403 = TelegramChannel(
        _settings(), client=httpx.Client(transport=httpx.MockTransport(proibido))
    )
    assert channel403.send(recipient="123456789", subject=None, body="oi").ok is False


@pytest.mark.parametrize(
    "channel,recipient,ok",
    [
        ("email", "a@b.com", True),
        ("email", "a@", False),
        ("email", "a" * 250 + "@b.com", False),
        ("whatsapp", "+5511999999999", True),
        ("whatsapp", "11999999999", False),
        ("whatsapp", "+55", False),
        ("telegram", "123456789", True),
        ("telegram", "@usuario_teste", True),
        ("telegram", "abc", False),
        ("telegram", "12", False),
    ],
)
def test_validacao_de_destinatario(channel, recipient, ok):
    from notifica_hub.channels.base import validate_recipient_for_channel

    error = validate_recipient_for_channel(channel, recipient)
    assert (error is None) == ok
