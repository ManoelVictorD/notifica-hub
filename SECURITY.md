# Política de segurança — notifica-hub

## Como reportar uma vulnerabilidade

**Não abra issue pública.** Reporte em privado:

- **E-mail:** victorduarterabelo@gmail.com (assunto: `[notifica-hub] vulnerabilidade`)
- **Ou:** reporte privado de vulnerabilidade do GitHub (aba Security → Report a vulnerability)

Prazo de resposta: até **7 dias** para o primeiro retorno; correção de falha
crítica em até **30 dias**. Você será creditado no `CHANGELOG.md` se quiser.

## Escopo

Este repositório (API + demo estática). O que o projeto faz com dados:

- **Dados guardados:** mensagens enviadas (canal, destinatário, corpo) no banco
  SQLite local do operador — só para retentativa e reprocessamento da DLQ.
- **Auditoria:** só metadados (canal, modelo, destinatário mascarado, status) —
  nunca o corpo da mensagem, nunca segredo.
- **Logs:** sem segredo, sem dado pessoal completo (destinatário mascarado).
- **Nada sai do servidor do operador:** a API não envia dado a nenhum terceiro
  além dos provedores que o próprio operador configurou (SMTP, WhatsApp, Telegram).

## O que NÃO é vulnerabilidade aqui (por desenho)

- A chave de API é única por instância e o rate limiting é por instância
  (sem estado compartilhado) — ver `THREAT-MODEL.md`.
- O banco SQLite é local do operador; quem tem acesso ao disco do servidor tem
  acesso ao banco — proteja o servidor (o projeto não promete criptografia de
  disco; documente o risco no seu ambiente).
- A demo do GitHub Pages é estática e simulada: nenhum dado real passa por ela.
