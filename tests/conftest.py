"""Fixtures dos testes de integração — API real (TestClient) com canais falsos.

A API sobe de verdade (HTTP via TestClient); só os canais externos são falsos:
o FakeChannel registra as chamadas e pode ser programado para falhar N vezes,
o que exercita retentativa e DLQ sem rede.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from notifica_hub.app import create_app
from notifica_hub.channels.base import SendResult
from notifica_hub.config import Settings
from notifica_hub.queue import Queue
from notifica_hub.store import Store

TEST_API_KEY = "chave-de-teste-1234567890abcdef"
HEADERS = {"X-API-Key": TEST_API_KEY}


class FakeChannel:
    """Canal falso: registra envios e falha `fail_times` vezes antes de passar."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.calls: list[dict] = []
        self.fail_times = 0

    def configured(self) -> bool:
        return True

    def validate_recipient(self, recipient: str) -> str | None:
        return None

    def send(self, *, recipient: str, subject: str | None, body: str) -> SendResult:
        self.calls.append({"recipient": recipient, "subject": subject, "body": body})
        if self.fail_times > 0:
            self.fail_times -= 1
            return SendResult.failure("falha simulada pelo teste")
        return SendResult.success(f"fake-{self.name}-123")


def make_settings(tmp_path, **overrides) -> Settings:
    values = {
        "NOTIFICA_ENV": "dev",
        "NOTIFICA_API_KEY": TEST_API_KEY,
        "NOTIFICA_DB_PATH": str(tmp_path / "test.db"),
        "NOTIFICA_WORKER_MODE": "sync",
        "NOTIFICA_MAX_RETRIES": 2,
        "NOTIFICA_RETRY_BASE_SECONDS": 0,
        "NOTIFICA_RATE_LIMIT_PER_MINUTE": 1000,
        "NOTIFICA_MAX_BODY_BYTES": 262144,
        "SMTP_HOST": "smtp.exemplo.com",
        "SMTP_PORT": 587,
        "SMTP_FROM": "remetente@exemplo.com",
        "WHATSAPP_PROVIDER_URL": "https://provedor.exemplo.com/enviar",
        "WHATSAPP_TOKEN": "token-teste",
        "TELEGRAM_BOT_TOKEN": "123456:token-teste",
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def fakes():
    return {name: FakeChannel(name) for name in ("email", "whatsapp", "telegram")}


@pytest.fixture
def app_client(tmp_path, fakes):
    settings = make_settings(tmp_path)
    store = Store(settings.db_path)
    queue = Queue(store, fakes, settings)
    app = create_app(settings, store=store, queue=queue)
    with TestClient(app) as client:
        yield client, fakes, store, settings


@pytest.fixture
def client(app_client):
    return app_client[0]


@pytest.fixture
def app_no_whatsapp(tmp_path, fakes):
    """App sem WhatsApp configurado — para o teste de canal indisponível (409)."""
    settings = make_settings(
        tmp_path,
        WHATSAPP_PROVIDER_URL="",
        WHATSAPP_TOKEN="",
        NOTIFICA_DB_PATH=str(tmp_path / "t2.db"),
    )
    store = Store(settings.db_path)
    queue = Queue(store, fakes, settings)
    app = create_app(settings, store=store, queue=queue)
    with TestClient(app) as test_client:
        yield test_client, fakes, store, settings


@pytest.fixture
def small_body_app(tmp_path, fakes):
    """App com teto de payload minúsculo — para o teste de 413."""
    settings = make_settings(tmp_path, NOTIFICA_MAX_BODY_BYTES=64)
    store = Store(settings.db_path)
    queue = Queue(store, fakes, settings)
    app = create_app(settings, store=store, queue=queue)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def low_limit_app(tmp_path, fakes):
    """App com rate limit de 3/min — para o teste de 429."""
    settings = make_settings(tmp_path, NOTIFICA_RATE_LIMIT_PER_MINUTE=3)
    store = Store(settings.db_path)
    queue = Queue(store, fakes, settings)
    app = create_app(settings, store=store, queue=queue)
    with TestClient(app) as test_client:
        yield test_client, store


def send_email(client, **overrides):
    payload = {
        "channel": "email",
        "to": "cliente@exemplo.com",
        "body": "Olá, teste.",
    }
    payload.update(overrides)
    return client.post("/v1/enviar", json=payload, headers=HEADERS)
