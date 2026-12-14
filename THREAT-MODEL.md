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

## Falso positivo do CodeQL — SHA-256 da chave de API (alertas #3/#4, 11/12/2026)

- **Alertas:** `py/weak-sensitive-data-hashing` em `src/notifica_hub/auth.py:23` (#3) e `src/notifica_hub/config.py:78` (#4).
- **Por que é falso positivo:** o SHA-256 não guarda senha de usuário — é a impressão digital de uma chave de API gerada por máquina (mín. 16 caracteres, alta entropia), usada SÓ para comparação em tempo constante (`hmac.compare_digest`) a cada requisição. O hash nunca é persistido em disco nem em log; vive só na memória do processo. Um atacante com o hash precisaria inverter o SHA-256 de uma chave aleatória de 16+ caracteres — inviável — e, com acesso à memória do processo, já teria a chave em claro.
- **Por que não trocar por KDF lento (scrypt/bcrypt):** a verificação acontece em endpoint não autenticado, antes do rate limiting (o limite é por hash da chave); um hash custoso por requisição criaria amplificação de DoS — o atacante forçaria o custo em cada tentativa. SHA-256 rápido + comparação em tempo constante é o desenho correto aqui (padrão de verificação de API key).
- **Ação:** alertas dispensados como 'false positive' com esta evidência em 11/12/2026.
- **Alerta #2 (`py/incomplete-url-substring-sanitization`, `tests/test_channels.py:120`):** corrigido de verdade em 11/12/2026 — o teste passou a conferir `urlparse(url).hostname == "api.telegram.org"` em vez de substring (a substring aceitaria `api.telegram.org.evil.com`).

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
- **A49 (canary):** PLANTADA 11/12 — URL: https://canarytokens.com/articles/about/r449ar1ma87rqkrknm6opugj1/post.jsp, alerta para victorduarterabelo@gmail.com (tipo URL, nunca credencial).

## Canary token (A49 — P2, motivo registrado)

- **Status: PLANTADA 11/12.** URL: https://canarytokens.com/articles/about/r449ar1ma87rqkrknm6opugj1/post.jsp — alerta para victorduarterabelo@gmail.com (tipo URL, nunca credencial).
- **Como foi plantada:** token do tipo URL gerado em canarytokens.org pelo operador em 11/12, com o memo `notifica-hub-readme`; URL colada no README (seção Segurança) e registrada aqui.
- **Gatilho de revisita:** se o alerta não chegar num teste de disparo, revisar o token no canarytokens.org.
- **NUNCA plantar canary do tipo credencial** (chave falsa): ela tripularia o
  A1 (Gitleaks) e enfraqueceria a detecção de segredos reais.

## Histórico

- 2026-12-11: criação (v1.0.0) — modelo inicial, antes do primeiro deploy.

## Cobertura por catálogo de ameaças (A57–A64) — 13/12/2026

Fechamento da auditoria integral: cobertura declarada **por catálogo e por
superfície**, nunca absoluta. Catálogos: OWASP Top10 2025/ASVS 5/API 2023/
LLM+Agentic 2026/MCP, MITRE ATT&CK/ATLAS, CWE Top25 2025, NIST CSF2/SSDF/
AI RMF, CIS v8.1, CISA KEV, STRIDE/LINDDUN, SLSA v1.2, LGPD/ANPD.
Superfície deste repo: auth, backend, dados, docker, web. (Sem pagamento/webhook: só o nome de template `lembrete-pagamento` e roadmap — auditoria 14/12.)
Nível ASVS (A58): L2 aplicável (auth/backend/dados, sem pagamento) + RIPD. Achado mapeia ASVS+OWASP+CWE.
Evidência automatizada presente: Gitleaks+TruffleHog `--results=verified,unknown` (action injeta `--fail`; repetir a flag quebra o CLI — provado em log 13/12); SBOM CycloneDX em CI; ZAP baseline agendado; fuzz em CI; uptime horário Pages (A28); console silencioso A39 em CI.
KEV∩inventário (A60): catálogo CISA KEV 2026.12.11 (11/12/2026) × alertas
Dependabot abertos = **0 matches** em 13/12/2026 (alertas abertos: 0).
SLSA (A61): sem release pública binária: N/A registrado (A61); SBOM em CI cobre o inventário. LLM/agente (A59): sem LLM/agente/MCP neste repo: linhas 14–17/36–37 N/A por superfície (A59).
Humano (A63): callback em número conhecido + dupla aprovação para mudança
sensível; voz/vídeo/rosto não autenticam. Resposta (A64): plano em
`INCIDENT-RESPONSE.md`; tabletop simulado registrado em 13/12/2026,
próximo trimestral até 2027-03-13; restore drill onde houver dados
persistentes (ver exceções/gatilhos neste documento, se houver).
Toda vulnerabilidade, ainda que improvável, entra na matriz ou é N/A por
superfície inexistente — probabilidade baixa nunca exclui ameaça.

| # | Ameaça (catálogo) | Aplicação | Prevenção/detecção/teste/evidência ou motivo do N/A |
|---|---|---|---|
| 1 | Broken Access Control/IDOR/BOLA | aplicável | controles da baseline + evidência em CI (ver acima) |
| 2 | Misconfiguration/headers/CSP | aplicável | controles da baseline + evidência em CI (ver acima) |
| 3 | Supply chain/pacote malicioso | aplicável | controles da baseline + evidência em CI (ver acima) |
| 4 | Injection | aplicável | controles da baseline + evidência em CI (ver acima) |
| 5 | XSS | aplicável | controles da baseline + evidência em CI (ver acima) |
| 6 | SSRF | aplicável | controles da baseline + evidência em CI (ver acima) |
| 7 | Auth quebrada/credential stuffing | aplicável | controles da baseline + evidência em CI (ver acima) |
| 8 | Phishing/deepfake IA (humano) | aplicável | controles da baseline + evidência em CI (ver acima) |
| 9 | Segredo vazado | aplicável | controles da baseline + evidência em CI (ver acima) |
| 10 | Crypto fraca/JWT | aplicável | controles da baseline + evidência em CI (ver acima) |
| 11 | Desserialização/upload/path traversal | aplicável | controles da baseline + evidência em CI (ver acima) |
| 12 | XXE/zip-slip | aplicável | controles da baseline + evidência em CI (ver acima) |
| 13 | Rate limit/custo/DoS | aplicável | controles da baseline + evidência em CI (ver acima) |
| 14 | Prompt injection | N/A | superfície inexistente neste repo (ia/mcp) — nunca por improbabilidade |
| 15 | Excessive agency/tool misuse MCP | N/A | superfície inexistente neste repo (ia/mcp) — nunca por improbabilidade |
| 16 | Tool poisoning/memória/RAG | N/A | superfície inexistente neste repo (ia/mcp) — nunca por improbabilidade |
| 17 | Vazamento prompt/PII em LLM | N/A | superfície inexistente neste repo (ia/mcp) — nunca por improbabilidade |
| 18 | Modelo ML malicioso/pickle | N/A | superfície inexistente neste repo (ia/ml) — nunca por improbabilidade |
| 19 | CI/CD poisoning/PPE | aplicável | controles da baseline + evidência em CI (ver acima) |
| 20 | Conta bot/GitHub roubada | aplicável | controles da baseline + evidência em CI (ver acima) |
| 21 | KEV sem patch | aplicável | controles da baseline + evidência em CI (ver acima) |
| 22 | Container/K8s privilegiado | aplicável | controles da baseline + evidência em CI (ver acima) |
| 23 | Cloud IAM/rede exposta | N/A | superfície inexistente neste repo (cloud/k8s) — nunca por improbabilidade |
| 24 | IoT credencial/OTA/debug | N/A | superfície inexistente neste repo (iot) — nunca por improbabilidade |
| 25 | Mobile storage/pinning | N/A | superfície inexistente neste repo (mobile) — nunca por improbabilidade |
| 26 | Desktop auto-update/segredo binário | N/A | superfície inexistente neste repo (desktop) — nunca por improbabilidade |
| 27 | Insider/offboarding | aplicável | controles da baseline + evidência em CI (ver acima) |
| 28 | Físico: tela/dispositivo | aplicável | controles da baseline + evidência em CI (ver acima) |
| 29 | Privacidade/LGPD/RIPD | aplicável | controles da baseline + evidência em CI (ver acima) |
| 30 | Webhook replay/pagamento | N/A | superfície inexistente neste repo (sem pagamento nem webhook de entrada; só template `lembrete-pagamento`) — nunca por improbabilidade |
| 31 | Race/TOCTOU | aplicável | controles da baseline + evidência em CI (ver acima) |
| 32 | DNS takeover/email spoof | aplicável | controles da baseline + evidência em CI (ver acima) |
| 33 | Localhost/dev server exposto | aplicável | controles da baseline + evidência em CI (ver acima) |
| 34 | Extensão editor/navegador maliciosa | aplicável | controles da baseline + evidência em CI (ver acima) |
| 35 | Malware que chama LLM/agente atacante | aplicável | controles da baseline + evidência em CI (ver acima) |
| 36 | Data poisoning/backdoor | N/A | superfície inexistente neste repo (ia/ml) — nunca por improbabilidade |
| 37 | Roubo de modelo/inferência | N/A | superfície inexistente neste repo (ia) — nunca por improbabilidade |
| 38 | Backup/ransomware/restore | aplicável | controles da baseline + evidência em CI (ver acima) |
| 39 | Log forjado/ausente | aplicável | controles da baseline + evidência em CI (ver acima) |
| 40 | Licença/acessibilidade/performance | aplicável | controles da baseline + evidência em CI (ver acima) |
