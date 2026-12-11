"""Testes da fila — retentativa, DLQ, reprocessamento e backoff (A22)."""

from __future__ import annotations

import time

from conftest import HEADERS, send_email

from notifica_hub.queue import backoff_seconds


def test_falha_uma_vez_depois_envia(client, app_client):
    _c, fakes, store, _st = app_client
    fakes["email"].fail_times = 1
    created = send_email(client).json()
    assert created["status"] == "sent"
    assert created["attempts"] == 2
    assert len(fakes["email"].calls) == 2
    entries = store.conn.execute(
        "SELECT action FROM audit WHERE message_id = ? ORDER BY id", (created["id"],)
    ).fetchall()
    assert [row[0] for row in entries] == ["enfileirado", "retentativa", "enviado"]


def test_falha_sempre_vai_para_dlq(client, app_client):
    _c, fakes, store, _st = app_client
    fakes["email"].fail_times = 99
    created = send_email(client).json()
    assert created["status"] == "dead"
    assert created["attempts"] == 3  # max_retries=2 -> 3 tentativas no total
    assert created["last_error"] == "falha simulada pelo teste"
    dlq = client.get("/v1/dlq", headers=HEADERS)
    assert len(dlq.json()) == 1
    assert dlq.json()[0]["id"] == created["id"]
    stats = client.get("/v1/estatisticas", headers=HEADERS).json()
    assert stats["dlq"] == 1


def test_reprocessar_dlq_envia(client, app_client):
    _c, fakes, _s, _st = app_client
    fakes["email"].fail_times = 99
    created = send_email(client).json()
    assert created["status"] == "dead"
    fakes["email"].fail_times = 0
    response = client.post(f"/v1/dlq/{created['id']}/reprocessar", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["status"] == "sent"
    assert response.json()["attempts"] == 1  # tentativas zeradas no reprocessamento
    assert client.get("/v1/dlq", headers=HEADERS).json() == []


def test_reprocessar_mensagem_que_nao_esta_na_dlq_404(client):
    created = send_email(client).json()
    assert created["status"] == "sent"
    response = client.post(f"/v1/dlq/{created['id']}/reprocessar", headers=HEADERS)
    assert response.status_code == 404


def test_backoff_exponencial_com_teto():
    assert backoff_seconds(0, 30) == 30
    assert backoff_seconds(1, 30) == 60
    assert backoff_seconds(2, 30) == 120
    assert backoff_seconds(20, 30) == 3600  # teto de 1 hora


def test_process_due_so_pega_mensagem_vencida(app_client):
    _c, fakes, store, settings = app_client
    from notifica_hub.queue import Queue

    queue = Queue(store, fakes, settings)
    # Mensagem com próxima tentativa no futuro não é processada.
    message, _ = queue.enqueue(
        channel="email",
        recipient="a@b.com",
        subject=None,
        body="futuro",
        template=None,
        variables={},
        idempotency_key=None,
    )
    store.update_message(message["id"], status="retry", next_attempt_at=time.time() + 3600)
    assert queue.process_due(limit=10) == 0
    assert store.get_message(message["id"])["status"] == "retry"
    # Vencida, processa.
    store.update_message(message["id"], next_attempt_at=time.time() - 1)
    assert queue.process_due(limit=10) == 1
    assert store.get_message(message["id"])["status"] == "sent"
