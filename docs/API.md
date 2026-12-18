# Contrato da API/MCP — notifica-hub

Rotas/ferramentas detectadas no código: `/api/auth/login`, `/api/auth/me`, `/api/dashboard`, `/api/history`, `/api/products`, `/docs`, `/etc/passwd`, `/health`, `/home/`, `/login`, `/produtos`, `/redoc`, `/usr/bin/chromium`, `/usr/bin/chromium-browser`, `/usr/bin/google-chrome`, `/v1/auditoria`, `/v1/auditoria/verificar`, `/v1/dlq`, `/v1/enviar`, `/v1/estatisticas`, `/v1/mensagens`, `/v1/mensagens/id-que-nao-existe`, `/v1/mensagens/nao-existe`, `/v1/nao-existe`, `/v1/templates`, `/v1/templates/aviso-teste`.

Regras do contrato (ESP-05): validação na borda, erro genérico sem
vazar interno, autenticação/autorização fail-closed onde há escrita,
rate limit e timeout em chamada externa, idempotência em escrita
repetível, request-id e log JSON sem PII, `/health` para liveness.
Mudança incompatível sobe a versão maior (SemVer) e entra no CHANGELOG.
Carga: `tests/carga.k6.js` (p95 < 500ms) quando há serviço HTTP.
