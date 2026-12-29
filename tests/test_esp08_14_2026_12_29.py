"""ESP-11, ESP-12 e ESP-14 de 29/12/2026 sobre a API e a fila reais.

Corrida no uso unico: a mesma idempotency_key disparada em paralelo,
com barreira de largada, gera uma mensagem e um envio so, sobre a
linha de base sequencial. Poluicao de parametro em consulta, corpo e
cookie. Objeto com dois escopos: chave certa le e reprocessa, chave
errada nao le lista, objeto nem auditoria. Caso de uso e adivinhacao
de erro sobre o envio.
"""

import threading

from conftest import HEADERS

from notifica_hub.queue import Queue


def _payload(chave):
    return {
        "channel": "email",
        "to": "cliente@exemplo.com",
        "body": "primeira",
        "idempotency_key": chave,
    }


def test_corrida_mesma_chave_um_envio_so(app_client):
    client, fakes, store, settings = app_client
    sequencial = client.post("/v1/enviar", json=_payload("seq-1"), headers=HEADERS)
    repetida = client.post("/v1/enviar", json=_payload("seq-1"), headers=HEADERS)
    assert sequencial.status_code == repetida.status_code == 202
    assert sequencial.json()["id"] == repetida.json()["id"]

    fila = Queue(store, fakes, settings)
    resultados = []
    barreira = threading.Barrier(12)

    def disputar():
        barreira.wait(timeout=10)
        mensagem, _criada = fila.enqueue(
            channel="email",
            recipient="cliente@exemplo.com",
            subject=None,
            body="paralela",
            template=None,
            variables={},
            idempotency_key="paralela-1",
        )
        resultados.append(mensagem["id"])

    fios = [threading.Thread(target=disputar) for _ in range(12)]
    for fio in fios:
        fio.start()
    for fio in fios:
        fio.join(timeout=30)
    assert len(resultados) == 12
    assert len(set(resultados)) == 1
    envios = [c for c in fakes["email"].calls if c["body"] == "paralela"]
    assert len(envios) == 1


def test_poluicao_de_parametro_consulta_corpo_e_cookie(client, app_client):
    _c, fakes, _s, _st = app_client
    um = client.get("/v1/mensagens?limit=0&limit=1", headers=HEADERS)
    outro = client.get("/v1/mensagens?limit=1&limit=0", headers=HEADERS)
    assert sorted([um.status_code, outro.status_code]) == [200, 422]

    corpo = (
        b'{"channel": "telegram", "channel": "email",'
        b' "to": "cliente@exemplo.com", "body": "corpo duplicado"}'
    )
    resposta = client.post(
        "/v1/enviar",
        content=corpo,
        headers={**HEADERS, "Content-Type": "application/json"},
    )
    assert resposta.status_code == 202
    assert fakes["email"].calls[-1]["body"] == "corpo duplicado"

    so_cookie = client.get("/v1/mensagens", headers={"Cookie": "x-api-key=a; x-api-key=b"})
    assert so_cookie.status_code == 401


def test_dois_escopos_chave_errada_nao_le_objeto_nem_lista(client):
    criada = client.post("/v1/enviar", json=_payload("escopo-1"), headers=HEADERS)
    message_id = criada.json()["id"]
    errada = {"X-API-Key": "chave-de-outro-operador"}
    assert client.get(f"/v1/mensagens/{message_id}", headers=errada).status_code == 401
    assert client.get("/v1/mensagens", headers=errada).status_code == 401
    assert client.get("/v1/auditoria", headers=errada).status_code == 401
    assert client.post(f"/v1/dlq/{message_id}/reprocessar", headers=errada).status_code == 401
    assert client.get(f"/v1/mensagens/{message_id}", headers=HEADERS).status_code == 200


def test_caso_de_uso_enviar_e_consultar(client):
    resposta = client.post("/v1/enviar", json=_payload("caso-1"), headers=HEADERS)
    assert resposta.status_code == 202
    consulta = client.get(f"/v1/mensagens/{resposta.json()['id']}", headers=HEADERS)
    assert consulta.status_code == 200
    assert consulta.json()["channel"] == "email"


def test_adivinhacao_de_erro_canal_destinatario_e_modelo(client):
    assert (
        client.post(
            "/v1/enviar",
            json={"channel": "email", "to": "sem-arroba", "body": "oi"},
            headers=HEADERS,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/v1/enviar",
            json={"channel": "email", "to": "a@b.com", "template": "nao-existe", "variables": {}},
            headers=HEADERS,
        ).status_code
        == 404
    )
    assert client.get("/v1/mensagens/id-que-nao-existe", headers=HEADERS).status_code == 404
