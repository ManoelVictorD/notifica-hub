"""Teste adversário (A21) — a API é atacada como um atacante a atacaria.

Vetores: XSS, injeção de SQL, path traversal, tipos errados, dados gigantes,
nulos, unicode, idempotência com corpo diferente, erro sem vazamento.
"""

from __future__ import annotations

from conftest import HEADERS, send_email


def test_xss_no_corpo_nao_executa(client, app_client):
    _c, fakes, _s, _st = app_client
    payload = "<script>alert('xss')</script><img src=x onerror=alert(1)>"
    response = send_email(client, body=payload)
    assert response.status_code == 202
    # A resposta é JSON: o payload volta como string, nunca como HTML.
    assert response.headers["content-type"].startswith("application/json")
    assert fakes["email"].calls[0]["body"] == payload
    stored = client.get(f"/v1/mensagens/{response.json()['id']}", headers=HEADERS)
    assert stored.json()["subject"] is None


def test_injecao_sql_no_nome_do_template_422(client):
    response = client.post(
        "/v1/enviar",
        json={
            "channel": "email",
            "to": "a@b.com",
            "template": "x'; DROP TABLE messages; --",
            "variables": {},
        },
        headers=HEADERS,
    )
    assert response.status_code == 422
    # O banco continua íntegro: um envio normal ainda funciona.
    assert send_email(client).status_code == 202


def test_path_traversal_no_template_422(client):
    for name in ("../segredo", "..\\segredo", "/etc/passwd"):
        response = client.post(
            "/v1/enviar",
            json={"channel": "email", "to": "a@b.com", "template": name, "variables": {}},
            headers=HEADERS,
        )
        assert response.status_code == 422


def test_tipos_errados_422(client):
    assert (
        client.post(
            "/v1/enviar",
            json={"channel": 123, "to": "a@b.com", "body": "x"},
            headers=HEADERS,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/v1/enviar",
            json={"channel": "email", "to": ["a@b.com"], "body": "x"},
            headers=HEADERS,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/v1/enviar",
            json={"channel": "email", "to": "a@b.com", "body": {"texto": "x"}},
            headers=HEADERS,
        ).status_code
        == 422
    )


def test_corpo_com_nulo_e_unicode(client, app_client):
    _c, fakes, _s, _st = app_client
    response = send_email(client, body="Olá 👋 — café, R$ 10,00 — ünïcode ✓")
    assert response.status_code == 202
    assert response.json()["status"] == "sent"
    assert "👋" in fakes["email"].calls[0]["body"]


def test_variaveis_demais_422(client):
    variables = {f"v{i}": "x" for i in range(51)}
    response = client.post(
        "/v1/enviar",
        json={
            "channel": "email",
            "to": "a@b.com",
            "template": "boas-vindas",
            "variables": variables,
        },
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_idempotencia_com_corpo_diferente_devolve_a_original(client, app_client):
    _c, fakes, _s, _st = app_client
    first = client.post(
        "/v1/enviar",
        json={"channel": "email", "to": "a@b.com", "body": "original", "idempotency_key": "k-1"},
        headers=HEADERS,
    )
    second = client.post(
        "/v1/enviar",
        json={
            "channel": "email",
            "to": "outro@b.com",
            "body": "tentativa-de-troca",
            "idempotency_key": "k-1",
        },
        headers=HEADERS,
    )
    assert first.json()["id"] == second.json()["id"]
    assert len(fakes["email"].calls) == 1
    assert fakes["email"].calls[0]["body"] == "original"


def test_erro_nao_vaza_detalhe_interno(client):
    response = client.get("/v1/mensagens/id-que-nao-existe", headers=HEADERS)
    assert response.status_code == 404
    body = response.text.lower()
    assert "traceback" not in body
    assert "notifica_hub" not in body
    assert "/home/" not in body
    assert "sqlite" not in body


def test_canal_invalido_422(client):
    response = client.post(
        "/v1/enviar",
        json={"channel": "sms", "to": "+5511999999999", "body": "oi"},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_listagem_limitada_a_100(client):
    response = client.get("/v1/mensagens?limit=101", headers=HEADERS)
    assert response.status_code == 422
    response = client.get("/v1/mensagens?limit=100", headers=HEADERS)
    assert response.status_code == 200
