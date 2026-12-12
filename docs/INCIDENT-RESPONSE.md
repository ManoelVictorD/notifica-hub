# Plano de resposta a incidente — notifica-hub (A26)

1. **Quem age:** o mantenedor (Manoel Victor Duarte).
2. **Conter:** revogar e rotacionar a chave de API e os tokens de canal
   (SMTP/WhatsApp/Telegram) se houver suspeita de vazamento; parar o
   worker (`NOTIFICA_WORKER_MODE=off`) para congelar envios; preservar o
   banco SQLite e a trilha de auditoria para análise.
3. **Prazo:** vulnerabilidade crítica em até 24 h; importante na próxima
   janela de trabalho.
4. **Comunicar:** quem reportou recebe retorno pelo canal do SECURITY.md;
   correção registrada no repositório.
5. **Registrar:** post-mortem curto (o que aconteceu, o que foi corrigido,
   o que mudou para não repetir) e verificação da cadeia de auditoria
   (`GET /v1/auditoria/verificar`) após o incidente.
