"""Testes da API — envio, autenticação, validação, consulta e templates."""

from __future__ import annotations

from conftest import HEADERS, send_email


def test_health_sem_auth(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "1.0.0"
    assert data["channels_configured"] == {"email": True, "whatsapp": True, "telegram": True}


def test_root_sem_auth(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["nome"] == "notifica-hub"


def test_enviar_sem_chave_401(client):
    assert send_email(client).status_code == 202  # sanidade: com chave passa
    response = client.post("/v1/enviar", json={"channel": "email", "to": "a@b.com", "body": "x"})
    assert response.status_code == 401
    assert response.json()["detail"] == "não autorizado"


def test_enviar_chave_errada_401(client):
    response = client.post(
        "/v1/enviar",
        json={"channel": "email", "to": "a@b.com", "body": "x"},
        headers={"X-API-Key": "errada"},
    )
    assert response.status_code == 401


def test_enviar_email_direto_202_enviado(client, app_client):
    _c, fakes, _s, _st = app_client
    response = send_email(client)
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "sent"
    assert data["attempts"] == 1
    assert len(fakes["email"].calls) == 1
    assert fakes["email"].calls[0]["body"] == "Olá, teste."


def test_enviar_whatsapp_e_telegram(client, app_client):
    _c, fakes, _s, _st = app_client
    r1 = client.post(
        "/v1/enviar",
        json={"channel": "whatsapp", "to": "+5511999999999", "body": "oi no zap"},
        headers=HEADERS,
    )
    assert r1.status_code == 202 and r1.json()["status"] == "sent"
    r2 = client.post(
        "/v1/enviar",
        json={"channel": "telegram", "to": "123456789", "body": "oi no telegram"},
        headers=HEADERS,
    )
    assert r2.status_code == 202 and r2.json()["status"] == "sent"
    assert fakes["whatsapp"].calls[0]["body"] == "oi no zap"
    assert fakes["telegram"].calls[0]["body"] == "oi no telegram"


def test_enviar_com_template_renderiza(client, app_client):
    _c, fakes, _s, _st = app_client
    response = client.post(
        "/v1/enviar",
        json={
            "channel": "email",
            "to": "ana@exemplo.com",
            "template": "boas-vindas",
            "variables": {"nome": "Ana", "empresa": "Loja Exemplo"},
        },
        headers=HEADERS,
    )
    assert response.status_code == 202
    assert response.json()["status"] == "sent"
    body = fakes["email"].calls[0]["body"]
    assert "Ana" in body and "Loja Exemplo" in body


def test_enviar_template_variavel_ausente_422(client):
    response = client.post(
        "/v1/enviar",
        json={"channel": "email", "to": "a@b.com", "template": "boas-vindas", "variables": {}},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_enviar_template_inexistente_404(client):
    response = client.post(
        "/v1/enviar",
        json={"channel": "email", "to": "a@b.com", "template": "nao-existe", "variables": {}},
        headers=HEADERS,
    )
    assert response.status_code == 404


def test_enviar_template_e_body_422(client):
    response = send_email(client, template="boas-vindas", body="x", variables={})
    assert response.status_code == 422


def test_enviar_sem_template_nem_body_422(client):
    response = client.post(
        "/v1/enviar", json={"channel": "email", "to": "a@b.com"}, headers=HEADERS
    )
    assert response.status_code == 422


def test_enviar_email_invalido_422(client):
    assert send_email(client, to="nao-e-email").status_code == 422
    assert send_email(client, to="a@").status_code == 422


def test_enviar_telefone_invalido_422(client):
    response = client.post(
        "/v1/enviar",
        json={"channel": "whatsapp", "to": "11999999999", "body": "oi"},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_enviar_chat_telegram_invalido_422(client):
    response = client.post(
        "/v1/enviar",
        json={"channel": "telegram", "to": "abc", "body": "oi"},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_enviar_assunto_no_whatsapp_422(client):
    response = client.post(
        "/v1/enviar",
        json={"channel": "whatsapp", "to": "+5511999999999", "body": "oi", "subject": "x"},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_enviar_template_de_outro_canal_422(client):
    response = client.post(
        "/v1/enviar",
        json={
            "channel": "whatsapp",
            "to": "+5511999999999",
            "template": "boas-vindas",
            "variables": {"nome": "Ana", "empresa": "X"},
        },
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_enviar_canal_nao_configurado_409(app_no_whatsapp):
    test_client, _fakes, _s, _st = app_no_whatsapp
    response = test_client.post(
        "/v1/enviar",
        json={"channel": "whatsapp", "to": "+5511999999999", "body": "oi"},
        headers=HEADERS,
    )
    assert response.status_code == 409
    assert "não configurado" in response.json()["detail"]


def test_obter_mensagem_por_id(client):
    created = send_email(client).json()
    response = client.get(f"/v1/mensagens/{created['id']}", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_obter_mensagem_inexistente_404(client):
    assert client.get("/v1/mensagens/nao-existe", headers=HEADERS).status_code == 404


def test_listar_mensagens_com_filtros(client):
    send_email(client)
    send_email(client, to="outro@exemplo.com")
    client.post(
        "/v1/enviar",
        json={"channel": "telegram", "to": "123456789", "body": "oi"},
        headers=HEADERS,
    )
    response = client.get("/v1/mensagens?channel=email", headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()) == 2
    response = client.get("/v1/mensagens?status=sent", headers=HEADERS)
    assert len(response.json()) == 3
    assert client.get("/v1/mensagens?status=invalido", headers=HEADERS).status_code == 422


def test_idempotencia_mesma_chave_um_envio(client, app_client):
    _c, fakes, _s, _st = app_client
    payload = {
        "channel": "email",
        "to": "a@b.com",
        "body": "primeira",
        "idempotency_key": "pedido-123",
    }
    first = client.post("/v1/enviar", json=payload, headers=HEADERS)
    second = client.post("/v1/enviar", json={**payload, "body": "segunda"}, headers=HEADERS)
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["id"] == second.json()["id"]
    assert len(fakes["email"].calls) == 1
    assert fakes["email"].calls[0]["body"] == "primeira"


def test_estatisticas(client):
    send_email(client)
    response = client.get("/v1/estatisticas", headers=HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["by_status"]["sent"] == 1
    assert data["by_channel"]["email"] == 1
    assert data["dlq"] == 0
    assert data["chain_ok"] is True
    assert data["audit_entries"] >= 2


def test_auditoria_lista_e_verifica(client):
    send_email(client)
    response = client.get("/v1/auditoria", headers=HEADERS)
    assert response.status_code == 200
    actions = {entry["action"] for entry in response.json()}
    assert "enfileirado" in actions and "enviado" in actions
    verify = client.get("/v1/auditoria/verificar", headers=HEADERS)
    assert verify.json()["ok"] is True


def test_templates_crud(client):
    created = client.post(
        "/v1/templates",
        json={
            "name": "aviso-teste",
            "channel": "email",
            "subject_template": "Aviso para {{ nome }}",
            "body_template": "Olá {{ nome }}, aviso.",
        },
        headers=HEADERS,
    )
    assert created.status_code == 201
    listed = client.get("/v1/templates", headers=HEADERS)
    assert any(t["name"] == "aviso-teste" for t in listed.json())
    assert any(t["name"] == "boas-vindas" for t in listed.json())  # modelo padrão
    deleted = client.delete("/v1/templates/aviso-teste", headers=HEADERS)
    assert deleted.status_code == 204
    assert client.delete("/v1/templates/aviso-teste", headers=HEADERS).status_code == 404


def test_template_sintaxe_invalida_422(client):
    response = client.post(
        "/v1/templates",
        json={"name": "ruim", "channel": "email", "body_template": "Olá {{ nome "},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_headers_de_seguranca(client):
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "x-request-id" in response.headers


def test_payload_maior_que_o_limite_413(small_body_app):
    big = "x" * 200
    response = small_body_app.post(
        "/v1/enviar",
        json={"channel": "email", "to": "a@b.com", "body": big},
        headers=HEADERS,
    )
    assert response.status_code == 413


def test_rota_inexistente_404(client):
    assert client.get("/v1/nao-existe", headers=HEADERS).status_code == 404
