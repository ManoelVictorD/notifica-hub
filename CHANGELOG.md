# Changelog — notifica-hub

Todas as mudanças relevantes deste projeto, em pt-BR.

## [1.0.0] — 2026-12-11

### Adicionado

- API FastAPI com três canais: e-mail (SMTP), WhatsApp (provedor configurável)
  e Telegram (Bot API).
- Modelos (templates) com Jinja2 em sandbox; modelos padrão `boas-vindas`,
  `codigo-verificacao`, `lembrete-pagamento` e `aviso-geral`.
- Fila persistente (SQLite) com retentativas (backoff exponencial, teto de 1 h),
  DLQ e reprocessamento manual.
- Auditoria imutável com hash chain (SHA-256) + endpoint de verificação.
- Idempotência por `idempotency_key`.
- Autenticação por API key (hash em memória, tempo constante) + rate limiting
  por chave (429 + `Retry-After`).
- OpenAPI (`/openapi.json`); CLI (`servidor`, `enviar`, `estatisticas`,
  `verificar-auditoria`); Docker + Docker Compose.
- Painel de demonstração/observabilidade no GitHub Pages (violeta-escuro,
  lilás-claro e verde — identidade própria).
- Testes de integração reais (TestClient) + teste adversário + fuzzing (Atheris).
- CI completo: Gitleaks (+ trava A51), TruffleHog, pip-audit, Semgrep, CodeQL
  (`security-extended`), Trivy, zizmor, actions.lock, Scorecard, dependency
  review, Socket.dev, ZAP DAST, console silencioso na demo (A39).
- `SECURITY.md`, `THREAT-MODEL.md`, `docs/architecture.md`.
