# notifica-hub — Arquitetura

> Uma API, todos os canais: e-mail, WhatsApp e Telegram, com fila, retentativas,
> DLQ e auditoria imutável. Em pt-BR. FastAPI + Python 3.12 + SQLite.

## Validação da dor (6 perguntas — antes de codar)

1. **Quem paga:** dev/CTO de PME com 2+ apps que notificam clientes (e-commerce,
   SaaS, clínica, escola) — ex.: dono de loja que avisa o pedido por e-mail,
   WhatsApp e Telegram.
2. **Qual dor:** cada app reimplementa envio do zero; quando o provedor falha, a
   mensagem some sem registro, sem retentativa e sem prova — o cliente não é
   avisado e ninguém prova nada.
3. **O que ele usa hoje:** SMTP direto espalhado por app, sem fila; log solto; ou
   serviço pago por canal (um por canal), sem auditoria unificada.
4. **Quanto vale resolver:** cada notificação perdida é venda, cobrança ou aviso
   legal perdido; incidente de comunicação sem trilha de auditoria é risco LGPD
   (art. 48 — comunicação ao titular).
5. **Como ele descobre o produto:** GitHub, busca por "notificação API pt-BR",
   comunidade dev brasileira.
6. **Menor entregável que prova o valor:** API com 3 canais + fila com
   retentativa + DLQ + auditoria imutável + painel de observabilidade — este repo.

## Visão geral

```
chamador ── X-API-Key ──▶ FastAPI (/v1) ──▶ fila (SQLite) ──▶ worker ──▶ canal
                              │                 │                          ├─ SMTP (e-mail)
                              │                 ├─ DLQ (dead)            ├─ HTTP (WhatsApp)
                              │                 └─ auditoria (hash chain) └─ Telegram Bot API
                              └─ rate limit (token bucket por chave)
```

## Decisões de arquitetura

| Decisão | Por quê |
|---|---|
| FastAPI + Pydantic | Validação de entrada por schema (A9), OpenAPI automática, testável com TestClient real. |
| SQLite (WAL), sem ORM | Zero servidor externo, custo zero, backup é copiar o arquivo; SQL direto e auditável. Transações atômicas (A22). |
| Worker em thread, não processo separado | Um binário só, como o fila-tarefas: sobe com `python -m notifica_hub servidor`. Modo `sync` para testes e CLI. |
| Jinja2 SandboxedEnvironment + StrictUndefined | Modelo é dado do operador, variável é entrada não confiável: sandbox bloqueia fuga; variável ausente é erro 422, nunca silêncio. |
| Auditoria com hash chain (SHA-256) | Append-only + elo por entrada: adulterar ou apagar quebra a cadeia e a verificação detecta (B6). |
| API key em env, só o hash em memória | Sem conta de usuário, sem senha armazenada; comparação em tempo constante (B1 adaptado). |
| Rate limiting em memória (token bucket) | Por chave de API; 429 com `Retry-After` (B8). Multi-instância: o limite vale por instância (ver THREAT-MODEL.md). |
| Idempotência por chave | A mesma `idempotency_key` nunca gera dois envios (A22). |
| Sem `docs` por padrão | `/docs` e `/redoc` desligados; ligar só local (`NOTIFICA_DOCS=true`). OpenAPI JSON (`/openapi.json`) continua público — é documentação. |
| Sem servidor de e-mail próprio | SMTP do provedor que o operador já usa (B22 adaptado: nada de operar e-mail). |

## Máquina de estados (A22)

```
queued ──▶ sending ──▶ sent        (terminal)
   │           │
   │           ├─▶ retry ──▶ sending ... (backoff 2^n × base, teto 1 h)
   │           │
   │           └─▶ dead (DLQ) ──▶ queued (reprocessamento manual)
```

- `queued`: aguardando o worker. `sending`: tentativa em curso. `sent`: entregue
  ao provedor (não é prova de leitura — o provedor confirma recebimento, não leitura).
- `retry`: falhou, aguarda o próximo backoff. `dead`: esgotou as tentativas
  (`max_retries`, padrão 3 tentativas no total) — vai para a DLQ.
- Toda transição é registrada na auditoria (`enfileirado`, `enviado`,
  `retentativa`, `dlq`, `reprocessado`).

## API (resumo)

| Método | Rota | Autenticação | Descrição |
|---|---|---|---|
| GET | `/` | não | Informações do serviço |
| GET | `/health` | não | Saúde + canais configurados |
| POST | `/v1/enviar` | X-API-Key | Enfileira um envio (202) |
| GET | `/v1/mensagens` | X-API-Key | Lista com filtros e paginação |
| GET | `/v1/mensagens/{id}` | X-API-Key | Detalhe de um envio |
| GET | `/v1/dlq` | X-API-Key | Mensagens na DLQ |
| POST | `/v1/dlq/{id}/reprocessar` | X-API-Key | Volta a mensagem para a fila |
| GET | `/v1/auditoria` | X-API-Key | Trilha de auditoria |
| GET | `/v1/auditoria/verificar` | X-API-Key | Verifica a hash chain |
| GET | `/v1/estatisticas` | X-API-Key | Contagens por status/canal |
| GET/POST/DELETE | `/v1/templates[/\{nome\}]` | X-API-Key | CRUD de modelos |
| GET | `/openapi.json` | não | Esquema OpenAPI |

Erros: 400/401/404/409/413/422/429 — sempre `{detail, error_id}` sem detalhe
interno (A8). 429 traz `Retry-After`.

## Segurança (mapa OWASP)

- **API Top 10:2023:** API1 (BOLA) — cada mensagem é do operador; não há
  multi-tenant nem acesso por objeto de outro usuário. API2 (auth) — API key
  por header, hash em memória, comparação constante. API3 (propriedade excessiva)
  — só os campos declarados no schema são lidos; campo extra enviado pelo
  cliente é ignorado pelo Pydantic e nunca chega ao banco ou ao canal.
  API4 (rate limiting) — token bucket por chave.
  API5 (BFLA) — sem papéis: uma chave, um operador. API7 (SSRF) — URL de
  provedor é do operador (env), nunca do chamador; Telegram usa URL fixa.
  API8 (configuração) — fail-closed em prod sem chave; headers de segurança.
  API9 (inventário) — OpenAPI pública, versionada (`/v1`).
- **Top 10:2025 (web):** A02 (configuração) — headers + CSP; A03 (supply chain)
  — lockfile, Dependabot, Trivy, Socket, actions por SHA + actions.lock;
  A05 (injeção) — SQL parametrizado, Jinja2 sandbox, sem concatenação;
  A09 (log/alerta) — logs sem segredo, auditoria hash chain; A10 (exceção) —
  erro em check/validação/transação resulta em negação/rollback, nunca liberação.
- **Teste adversário (A21):** `tests/test_adversarial.py` — XSS, injeção SQL,
  path traversal, tipos errados, dados gigantes, unicode, idempotência com
  corpo diferente, erro sem vazamento. Fuzzing (A46) em `fuzz/fuzz_target.py`.

## Estrutura do código

```
src/notifica_hub/
├── app.py          # fábrica FastAPI, middlewares, lifespan
├── config.py       # settings por env (fail-closed) + mascaramento
├── auth.py         # API key (hash + tempo constante) + rate limiter
├── store.py        # SQLite: mensagens, auditoria, modelos
├── audit.py        # hash chain append-only
├── templates.py    # Jinja2 sandbox + limites
├── queue.py        # worker, backoff, DLQ, idempotência
├── channels/       # email (SMTP), whatsapp (HTTP), telegram (Bot API)
├── api/            # schemas (Pydantic) + rotas
└── cli.py          # servidor / enviar / estatisticas / verificar-auditoria
tests/              # pytest — integração real (TestClient) + adversário
demo/               # painel estático do GitHub Pages (observabilidade)
fuzz/               # alvo Atheris (A46)
scripts/            # console_check.py — console silencioso (A39)
```

## Operação

- **Rodar:** `cp .env.example .env` → preencher `NOTIFICA_API_KEY` e o canal →
  `pip install -r requirements.txt` → `python -m notifica_hub servidor`.
- **Docker:** `docker compose up --build` (ver `Dockerfile`, usuário não-root).
- **Backup (B12 adaptado):** o banco é um arquivo SQLite — copiar `data/notifica.db`
  (com WAL) é o backup; restore é recolocar o arquivo. RPO/RTO: definidos pelo
  operador (o banco é local dele). Sem PITR (não há servidor de banco).
- **Rotação de chave:** gerar nova chave, atualizar `NOTIFICA_API_KEY`, reiniciar.
  A chave antiga morre no restart (não há persistência de chave).
- **LGPD (B7):** o operador é o controlador dos dados que envia; a API guarda o
  corpo só para retentativa/DLQ; a auditoria guarda só metadados mascarados.
  Exportar/apagar os dados de um destinatário: filtrar por `recipient` em
  `/v1/mensagens` e apagar as linhas no banco (documentado no README).
