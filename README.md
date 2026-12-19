# notifica-hub

> **Uma API, todos os canais: e-mail, WhatsApp e Telegram — com fila, retentativas, DLQ e auditoria imutável.**

Cada aplicativo reimplementa e-mail, WhatsApp e Telegram do zero. Quando o provedor falha, a mensagem some — sem registro, sem retentativa, sem prova. O **notifica-hub** é a camada única de notificações: você chama `POST /v1/enviar` e ele cuida do canal, da fila, da retentativa, da DLQ e da auditoria.

**Demonstração:** https://manoelvictord.github.io/notifica-hub/ — painel de observabilidade (enviar, fila, auditoria, estatísticas, canais), tudo simulado no navegador.

**Em pt-BR. Gratuito. Sem servidor externo: FastAPI + Python 3.12 + SQLite.**

## Captura de tela

![Captura de tela da interface do projeto](tests/visual-baselines/desktop.png)

## O que ele faz

- **Três canais, uma API** — e-mail (SMTP com STARTTLS), WhatsApp (provedor configurável por HTTP) e Telegram (Bot API oficial).
- **Modelos (templates)** — Jinja2 em sandbox, com variável ausente virando erro 422 em vez de silêncio. Modelos padrão: `boas-vindas`, `codigo-verificacao`, `lembrete-pagamento`, `aviso-geral`.
- **Fila com retentativas + DLQ** — backoff exponencial (teto de 1 h); esgotadas as tentativas, a mensagem vai para a DLQ e pode ser reprocessada — nada se perde.
- **Auditoria imutável** — cada entrada carrega o hash SHA-256 da anterior (hash chain). Adulterar ou apagar qualquer registro quebra a cadeia e a verificação detecta. Só metadados (destinatário mascarado), nunca o corpo.
- **Idempotência** — a mesma `idempotency_key` nunca gera dois envios.
- **Autenticação por API key + rate limiting** — chave em variável de ambiente (só o hash fica em memória), comparação em tempo constante, token bucket por chave com `429` + `Retry-After`.
- **OpenAPI** — esquema em `/openapi.json`; documentação interativa desligada por padrão (ligar só local com `NOTIFICA_DOCS=true`).
- **CLI** — `servidor`, `enviar`, `estatisticas`, `verificar-auditoria`.

## Começo rápido

```bash
git clone https://github.com/ManoelVictorD/notifica-hub.git
cd notifica-hub
cp .env.example .env   # preencha NOTIFICA_API_KEY e o canal que vai usar
pip install -r requirements.txt
python -m notifica_hub servidor   # http://127.0.0.1:8000
```

Com Docker:

```bash
docker compose up --build   # API em http://127.0.0.1:8000
```

### Enviar uma notificação

```bash
curl -X POST http://127.0.0.1:8000/v1/enviar \
  -H "X-API-Key: $NOTIFICA_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"channel": "email", "to": "cliente@exemplo.com",
       "template": "boas-vindas",
       "variables": {"nome": "Ana", "empresa": "Loja Exemplo"},
       "idempotency_key": "pedido-123"}'
# -> 202 {"id": "...", "status": "sent", ...}
```

Enviar texto direto (sem modelo):

```bash
curl -X POST http://127.0.0.1:8000/v1/enviar \
  -H "X-API-Key: $NOTIFICA_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"channel": "whatsapp", "to": "+5511999999999", "body": "Seu pedido saiu para entrega!"}'
```

### Consultar, reprocessar, auditar

```bash
curl http://127.0.0.1:8000/v1/mensagens -H "X-API-Key: $NOTIFICA_API_KEY"
curl http://127.0.0.1:8000/v1/dlq -H "X-API-Key: $NOTIFICA_API_KEY"
curl -X POST http://127.0.0.1:8000/v1/dlq/<id>/reprocessar -H "X-API-Key: $NOTIFICA_API_KEY"
curl http://127.0.0.1:8000/v1/auditoria/verificar -H "X-API-Key: $NOTIFICA_API_KEY"
curl http://127.0.0.1:8000/v1/estatisticas -H "X-API-Key: $NOTIFICA_API_KEY"
```

### CLI

```bash
python -m notifica_hub enviar --canal email --para cliente@exemplo.com --corpo "Olá!"
python -m notifica_hub estatisticas
python -m notifica_hub verificar-auditoria
```

## Configuração (.env)

| Variável | Padrão | Descrição |
|---|---|---|
| `NOTIFICA_ENV` | `dev` | `dev` ou `prod`. Em `prod`, sem `NOTIFICA_API_KEY` a API não sobe. |
| `NOTIFICA_API_KEY` | — | Chave de API (mín. 16 caracteres). Gere com `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`. |
| `NOTIFICA_DB_PATH` | `data/notifica.db` | Caminho do banco SQLite. |
| `NOTIFICA_WORKER_MODE` | `background` | `background`, `sync` (entrega inline) ou `off` (só enfileira). |
| `NOTIFICA_RATE_LIMIT_PER_MINUTE` | `60` | Requisições por minuto por chave. |
| `NOTIFICA_MAX_RETRIES` | `3` | Tentativas por mensagem (inclui a primeira). |
| `NOTIFICA_RETRY_BASE_SECONDS` | `30` | Base do backoff exponencial. |
| `NOTIFICA_MAX_BODY_BYTES` | `262144` | Teto do payload HTTP (256 KiB). |
| `NOTIFICA_DOCS` | `false` | Liga `/docs` e `/redoc` (só local). |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS` | — | E-mail (SMTP). Sem eles, o canal fica indisponível (409). |
| `WHATSAPP_PROVIDER_URL`, `WHATSAPP_TOKEN`, `WHATSAPP_INSTANCE` | — | WhatsApp (provedor HTTP). |
| `TELEGRAM_BOT_TOKEN` | — | Telegram (token do BotFather). |

## API (resumo)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | Saúde + canais configurados (sem auth) |
| POST | `/v1/enviar` | Enfileira um envio (202) |
| GET | `/v1/mensagens` | Lista com filtros (`status`, `channel`) e paginação |
| GET | `/v1/mensagens/{id}` | Detalhe de um envio |
| GET | `/v1/dlq` | Mensagens na DLQ |
| POST | `/v1/dlq/{id}/reprocessar` | Volta a mensagem para a fila |
| GET | `/v1/auditoria` | Trilha de auditoria |
| GET | `/v1/auditoria/verificar` | Verifica a hash chain |
| GET | `/v1/estatisticas` | Contagens por status/canal |
| GET/POST/DELETE | `/v1/templates[/{nome}]` | CRUD de modelos |
| GET | `/openapi.json` | Esquema OpenAPI |

Erros: `401` sem chave, `404` não encontrado, `409` canal não configurado, `413` payload grande, `422` entrada inválida, `429` limite atingido (com `Retry-After`). Erro nunca vaza detalhe interno — só `detail` + `error_id`.

## Máquina de estados

```
queued → sending → sent
              ├→ retry → sending … (backoff exponencial, teto 1 h)
              └→ dead (DLQ) → queued (reprocessamento manual)
```

## Desenvolvimento

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
python -m pytest -q
python scripts/console_check.py        # console silencioso na demo (A39)
pip-audit -r requirements.txt -r requirements-dev.txt
```

## Segurança

- Nenhum segredo no código nem no histórico (Gitleaks + TruffleHog em CI).
- Dependências auditadas (pip-audit + Trivy + Socket.dev), SAST (Semgrep + CodeQL `security-extended`), ZAP DAST semanal contra o site publicado.
- Modelo de ameaças em [`THREAT-MODEL.md`](THREAT-MODEL.md); reporte de vulnerabilidade em [`SECURITY.md`](SECURITY.md).
- LGPD: a API guarda o corpo da mensagem só para retentativa/DLQ; a auditoria guarda só metadados mascarados. Para exportar ou apagar os dados de um destinatário, filtre por `recipient` em `/v1/mensagens` e apague as linhas no banco (o operador é o controlador dos dados que envia).
- **Canary token (A49):** tripwire de detecção — https://canarytokens.com/articles/about/r449ar1ma87rqkrknm6opugj1/post.jsp — se alguém acessar essa URL, um alerta vai para o e-mail de monitoramento do mantenedor.

## Roadmap

- Agendamento (`scheduled_for`) e envio em lote.
- Webhook de entrega (callback assinado, idempotente).
- Migração do gerenciador de dependências para `uv` (`uv.lock`).
- Suporte a mais provedores de WhatsApp (adaptadores por provedor).
- Métricas Prometheus (`/metrics`).

## Licença

MIT — ver [`LICENSE`](LICENSE).


Matriz de camadas de testes (baseline A65): [docs/MATRIZ-TESTES.md](docs/MATRIZ-TESTES.md).

## Como usar

```bash
python3 -m pip install -r requirements.txt  # quando houver
```

Testes: rode a suíte do repositório antes de qualquer mudança (comando no `package.json`/CI). Contribuição: veja `CONTRIBUTING.md`.
