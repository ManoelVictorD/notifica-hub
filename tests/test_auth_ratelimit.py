"""Testes de autenticação e rate limiting (B1/B8)."""

from __future__ import annotations

import pytest
from conftest import TEST_API_KEY, send_email

from notifica_hub.auth import RateLimiter, hash_key, verify_key
from notifica_hub.config import Settings


def test_verify_key_correta_e_errada():
    expected = hash_key(TEST_API_KEY)
    assert verify_key(TEST_API_KEY, expected) is True
    assert verify_key("outra-chave", expected) is False
    assert verify_key(None, expected) is False
    assert verify_key("", expected) is False


def test_rate_limit_429_com_retry_after(low_limit_app):
    test_client, _store = low_limit_app
    for _ in range(3):
        assert send_email(test_client).status_code == 202
    response = send_email(test_client)
    assert response.status_code == 429
    assert "Retry-After" in response.headers
    assert int(response.headers["Retry-After"]) >= 1


def test_rate_limiter_token_bucket():
    limiter = RateLimiter(per_minute=2)
    assert limiter.allow("k")[0] is True
    assert limiter.allow("k")[0] is True
    allowed, retry_after = limiter.allow("k")
    assert allowed is False
    assert retry_after > 0
    # Outra chave tem o próprio balde.
    assert limiter.allow("outra")[0] is True


def test_prod_sem_chave_nao_sobe():
    with pytest.raises(RuntimeError, match="NOTIFICA_API_KEY"):
        settings = Settings(NOTIFICA_ENV="prod", NOTIFICA_API_KEY="")
        settings.validate_for_startup()


def test_chave_curta_nao_sobe():
    with pytest.raises(RuntimeError, match="16 caracteres"):
        settings = Settings(NOTIFICA_ENV="dev", NOTIFICA_API_KEY="curta")
        settings.validate_for_startup()
