"""Testes da auditoria — cadeia íntegra, adulteração detectada, mascaramento."""

from __future__ import annotations

import json

from conftest import HEADERS, send_email

from notifica_hub import audit as audit_log


def test_cadeia_integra_apos_varios_envios(client, app_client):
    _c, _f, store, _st = app_client
    send_email(client)
    send_email(client, to="b@exemplo.com")
    result = audit_log.verify_chain(store)
    assert result["ok"] is True
    assert result["checked"] >= 4  # enfileirado + enviado por mensagem


def test_adulterar_detalhe_quebra_a_cadeia(app_client):
    _c, _f, store, _st = app_client
    audit_log.record(store, actor="teste", action="teste", details={"x": 1})
    audit_log.record(store, actor="teste", action="teste2", details={"x": 2})
    assert audit_log.verify_chain(store)["ok"] is True
    store.conn.execute("UPDATE audit SET details_json = ? WHERE id = 1", ('{"x": 99}',))
    store.conn.commit()
    result = audit_log.verify_chain(store)
    assert result["ok"] is False
    assert result["broken_at_id"] == 1


def test_apagar_entrada_quebra_a_cadeia(app_client):
    _c, _f, store, _st = app_client
    audit_log.record(store, actor="teste", action="a", details={})
    audit_log.record(store, actor="teste", action="b", details={})
    audit_log.record(store, actor="teste", action="c", details={})
    store.conn.execute("DELETE FROM audit WHERE id = 2")
    store.conn.commit()
    result = audit_log.verify_chain(store)
    assert result["ok"] is False
    assert result["broken_at_id"] == 3  # a terceira perde o elo anterior


def test_auditoria_mascara_destinatario(client):
    send_email(client, to="ana.silva@exemplo.com")
    entries = client.get("/v1/auditoria", headers=HEADERS).json()
    recipients = [e["details"]["recipient"] for e in entries if "recipient" in e["details"]]
    assert recipients, "nenhuma entrada de auditoria com destinatário"
    for recipient in recipients:
        assert "ana.silva" not in recipient
        assert recipient == "***@exemplo.com"
    # O corpo nunca vai para a auditoria.
    raw = json.dumps(entries)
    assert "Olá, teste." not in raw
