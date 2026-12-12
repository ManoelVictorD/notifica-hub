"""Regressões da auditoria quíntupla 12/12/2026 (passadas 3+4)."""

from __future__ import annotations

import threading

import pytest
from conftest import HEADERS

from notifica_hub import audit as audit_log
from notifica_hub.queue import backoff_seconds
from notifica_hub.templates import TemplateError, render


def test_auditoria_concorrente_nao_quebra_cadeia(app_client):
    _c, _f, store, _st = app_client
    erros: list[Exception] = []

    def registrar(i: int) -> None:
        try:
            audit_log.record(store, actor="teste", action=f"a{i}")
        except Exception as exc:  # noqa: BLE001
            erros.append(exc)

    threads = [threading.Thread(target=registrar, args=(i,)) for i in range(30)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert erros == []
    assert audit_log.verify_chain(store)["ok"] is True


def test_backoff_com_attempt_adulterado_nao_estoura():
    assert backoff_seconds(100000, 30) == 3600
    assert backoff_seconds(-5, 30) == 30


def test_template_com_saida_gigante_e_recusado():
    with pytest.raises(TemplateError):
        render("{{ x * 100 }}", {"x": "a" * 2000})


def test_idempotencia_com_payload_diferente_devolve_original(client):
    payload = {
        "channel": "email",
        "to": "a@exemplo.com",
        "subject": "oi",
        "body": "corpo",
        "idempotency_key": "chave-1212",
    }
    primeira = client.post("/v1/enviar", json=payload, headers=HEADERS)
    assert primeira.status_code == 202
    outro = dict(payload, body="corpo diferente")
    resp = client.post("/v1/enviar", json=outro, headers=HEADERS)
    assert resp.status_code == 202
    assert resp.json()["id"] == primeira.json()["id"]


def test_mensagem_presa_em_sending_e_recuperada(app_client):
    _c, _f, store, _st = app_client
    msg = store.create_message(
        channel="email",
        recipient="a@exemplo.com",
        subject="oi",
        body="corpo",
        template=None,
        variables={},
        idempotency_key=None,
        max_retries=3,
    )
    store.update_message(msg["id"], status="sending")
    with store.lock:
        store.conn.execute(
            "UPDATE messages SET updated_at = updated_at - 10000 WHERE id = ?",
            (msg["id"],),
        )
        store.conn.commit()
    assert store.recover_stale_sending() == 1
    assert store.get_message(msg["id"])["status"] == "retry"
