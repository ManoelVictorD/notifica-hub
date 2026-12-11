# Modelo de ameaças — notifica-hub

> Categoria do projeto: **API sem dado de usuário de terceiros** (seção 1 +
> B3, B5, B8, B9, B10 da baseline; B1/B2/B4/B6/B7 adaptados — ver abaixo).
> Atualizado em 2026-12-11. Método: ativos → ameaças → controles → residuais.

## Ativos ("joias da coroa")

| Ativo | Onde vive | Impacto se comprometido |
|---|---|---|
| Chave de API (`NOTIFICA_API_KEY`) | Variável de ambiente do operador | Envio de mensagens em nome do operador; abuso do provedor (custo/spam) |
| Credenciais dos canais (SMTP, WhatsApp, Telegram) | Variáveis de ambiente do operador | Envio por qualquer canal; leitura de mensagens do bot |
| Banco SQLite (`data/notifica.db`) | Disco do servidor do operador | Histórico de mensagens (destinatários + corpos) |
| Trilha de auditoria (tabela `audit`) | No mesmo banco | Prova de envios; adulteração esconde envio indevido |

## Superfície de ataque

- `POST /v1/enviar` e demais rotas `/v1/*` (autenticadas por `X-API-Key`).
- `/health` e `/` (sem auth, só metadados).
- `/openapi.json` (sem auth, documentação).
- Variáveis de ambiente do operador; arquivo `.env` local.
- Dependências (FastAPI, httpx, Jinja2, etc.) e Actions do CI.
- Demo estática no GitHub Pages (sem backend, sem dado real).

## Ameaças e controles

| # | Ameaça | Controle | Status |
|---|---|---|---|
| 1 | Roubo da chave de API → envio em massa | Chave longa (mín. 16), só hash em memória, comparação em tempo constante, rate limiting por chave (429 + `Retry-After`), rotação por restart | Aplicado |
| 2 | Força bruta na chave | Rate limiting (60/min padrão) + 401 genérico (sem dizer se a chave existe) | Aplicado |
| 3 | Injeção (SQL/XSS/comando) via corpo, modelo ou variável | SQL parametrizado; Jinja2 sandbox + `StrictUndefined`; corpo tratado como texto, nunca renderizado como HTML; sem shell | Aplicado (testes em `test_adversarial.py`) |
| 4 | SSRF via URL de provedor | URL do provedor é do OPERADOR (env), nunca do chamador; Telegram usa URL fixa (`api.telegram.org`) | Aplicado |
| 5 | Vazamento de segredo em log/código/histórico | Gitleaks + TruffleHog em CI; pre-commit; logs e auditoria sem segredo nem corpo; `.env` no `.gitignore` | Aplicado |
| 6 | Adulteração da auditoria | Hash chain SHA-256 append-only; `GET /v1/auditoria/verificar` detecta alteração ou remoção | Aplicado |
| 7 | Mensagem perdida sem registro | Fila persistente + retentativa com backoff + DLQ + reprocessamento; falha de canal nunca é silêncio | Aplicado |
| 8 | Envio duplicado (retry do cliente) | `idempotency_key` única — mesma chave, mesma mensagem, um envio | Aplicado |
| 9 | Dependência vulnerável ou maliciosa | pip-audit + Trivy + Socket.dev em CI; Dependabot; lockfile; sem dependência por URL git/tarball; escopo conferido | Aplicado |
| 10 | Workflow de CI comprometido | Actions por SHA + `actions.lock` + zizmor; `persist-credentials: false`; permissões mínimas | Aplicado |
| 11 | Framing/clickjacking da demo | Frame-buster em JS (o Pages não permite header; `frame-ancestors` NUNCA na meta — A39) | Aplicado |
| 12 | Abuso do endpoint de envio (spam) | Rate limiting + teto de payload (256 KiB) + limites de campo (A9/A20) | Aplicado |
| 13 | Erro que vaza detalhe interno | Handler de erro genérico (`detail` + `error_id`); stack trace só no log do servidor | Aplicado |
| 14 | Modelo Jinja2 malicioso (fuga do sandbox) | `SandboxedEnvironment` sem filtros perigosos; fuzzing (Atheris) sobre `render()` | Aplicado |
| 15 | Canal não configurado → mensagem some | 409 explícito no envio; tentativa falha registrada e vai para DLQ | Aplicado |

## Riscos residuais (aceitos, com motivo)

| Risco | Motivo | Gatilho de revisita |
|---|---|---|
| Rate limiting por instância (sem estado compartilhado) | Instância única por desenho; multi-instância exigiria Redis (custo/complexidade) | Quando houver deploy multi-instância |
| Banco SQLite sem criptografia em repouso | Banco local do operador; criptografia de disco é responsabilidade do ambiente dele (documentado no `SECURITY.md`) | Se o projeto ganhar modo multi-tenant |
| `sent` = entregue ao provedor, não lido pelo destinatário | Confirmação de leitura depende de webhook por provedor (roadmap) | Quando o webhook de entrega entrar |
| Sem CAPTCHA nem bloqueio por conta | Uma chave por operador; não há cadastro público nem login de usuário final | Se houver cadastro público |

## Itens da baseline que NÃO se aplicam (com motivo)

- **B1 (auth gerenciada, MFA):** não há conta de usuário — só uma chave de API do
  operador. Autenticação forte aqui é chave longa + hash + tempo constante.
- **B2/B14–B18 (RLS):** não há Postgres/Supabase — o banco é SQLite local, sem
  multi-tenant. A autorização é "uma chave, um operador".
- **B4 (criptografia em repouso do provedor):** sem provedor de banco — ver
  residual acima.
- **B11 (upload):** não há upload de arquivo.
- **B12 (PITR):** sem servidor de banco — backup é copiar o arquivo SQLite
  (documentado em `docs/architecture.md`).
- **B13 (pagamentos):** não há pagamento.
- **B19–B32 (Supabase):** não há Supabase.
- **A27 (domínio):** o projeto não tem domínio próprio (usa `github.io`).
- **A29 (PWA):** a demo não é PWA (sem service worker).
- **A48 (modelos ML):** não há modelo de ML.
- **A7 (headers, lado servidor):** a API emite os headers (CSP, HSTS, nosniff,
  frame deny); a demo no Pages usa CSP via meta + SRI n/a (sem dependência
  externa) + frame-buster — o Pages não permite header.
- **A18 (Scorecard):** workflow presente; se a pontuação não subir por limitação
  do repositório pessoal, o motivo será registrado aqui.
- **A49 (canary):** URL canary plantada no README (ver abaixo) — gerada em
  canarytokens.org; se o alerta não chegar, o motivo será registrado aqui.

## Canary token (A49 — P2, motivo registrado)

- **Status: canary ainda não plantada.** Motivo: a geração exige o endpoint
  `https://canarytokens.org/generate`, que é inalcançável a partir deste
  ambiente de build — o DNS resolve para endereço não roteável
  (198.18.25.79) e a conexão nunca completa (3 tentativas em 11/12, cada uma
  abortando a sessão de execução). Não é falta de tentativa: é bloqueio de rede
  do ambiente.
- **Como plantar (1 passo, pelo operador ou no próximo ciclo com rede):**
  abrir https://canarytokens.org, gerar um token do tipo URL com o memo
  `notifica-hub-readme`, colar a URL no README (seção de demonstração) e
  registrar a data aqui. O alerta chega ao e-mail cadastrado na geração.
- **Gatilho de revisita:** próxima execução com rede liberada para
  canarytokens.org, ou revisão manual do operador.
- **NUNCA plantar canary do tipo credencial** (chave falsa): ela tripularia o
  A1 (Gitleaks) e enfraqueceria a detecção de segredos reais.

## Histórico

- 2026-12-11: criação (v1.0.0) — modelo inicial, antes do primeiro deploy.
