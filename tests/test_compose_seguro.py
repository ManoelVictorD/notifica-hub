"""Regressão A69 (auditoria 14/12): compose local não expõe a API na LAN
nem força ambiente dev (que relaxa SMTP_TLS)."""

from pathlib import Path

COMPOSE = (Path(__file__).resolve().parents[1] / "docker-compose.yml").read_text(encoding="utf-8")


def test_compose_porta_so_loopback():
    assert '"127.0.0.1:8000:8000"' in COMPOSE
    assert '"8000:8000"' not in COMPOSE


def test_compose_env_default_prod():
    assert "NOTIFICA_ENV: ${NOTIFICA_ENV:-prod}" in COMPOSE
    assert "NOTIFICA_ENV: dev" not in COMPOSE
