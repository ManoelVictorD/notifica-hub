# RUNBOOK de operação: notifica-hub

Procedimento operacional derivado do README, dos workflows,
do SLO, do plano de rollback e da resposta a incidentes deste
repositório (ESP-20, registrado em 2026-12-23). Nada aqui
substitui esses documentos; em conflito, eles vencem.

## O que é

Uma API, todos os canais: e-mail, WhatsApp e Telegram : com fila, retentativas, DLQ e auditoria imutável.

## Subida e verificação local

Comandos documentados no README:

```bash
pip install -r requirements.txt
python -m notifica_hub servidor   # http://127.0.0.1:8000
docker compose up --build   # API em http://127.0.0.1:8000
python -m notifica_hub enviar --canal email --para cliente@exemplo.com --corpo "Olá!"
python -m notifica_hub estatisticas
python -m notifica_hub verificar-auditoria
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
```

Antes de publicar: suíte de testes verde, CI verde no HEAD
novo e página publicada conferida como visitante (título,
conteúdo e console sem erro).

## Saúde e monitoramento

Workflows que guardam a operação:
- `canary-trava.yml` (Trava do canário (A49)): push, pull request, manual
- `ci.yml` (CI): push, pull request, manual
- `dependency-review.yml` (Dependency Review): pull request
- `fuzz.yml` (fuzz): agendado, push, pull request
- `mutacao.yml` (Mutação (mutmut)): agendado, manual
- `pages.yml` (Deploy Pages): push, manual
- `pre-commit.yml` (pre-commit): push, pull request
- `release.yml` (release): push
- `scorecard.yml` (Scorecard): agendado, push
- `secret-scan.yml` (Secret scan (TruffleHog --verify)): agendado, push, pull request, manual
- `socket-pip.yml` (socket): agendado, push, pull request
- `uptime.yml` (Monitoramento (uptime)): agendado, manual
- `zap.yml` (ZAP DAST (baseline)): agendado, push, manual

Alvos do SLO (`docs/SLO.md`):
- de erro mensal de 1% das verificações de uptime (quando há uptime).

Sinal de problema: workflow vermelho no HEAD, página fora do
ar ou conteúdo divergente do publicado. A primeira ação é
confirmar o sintoma na página publicada e no último run do
workflow, sem republicar por cima no escuro.

## Incidente

- 2. Conter: revogar e rotacionar a chave de API e os tokens de canal
- 4. Comunicar: quem reportou recebe retorno pelo canal do SECURITY.md;

Registrar o incidente com horário, sintoma, causa e correção;
a correção entra na mesma passada, com teste que reprova se o
problema voltar, e a página é conferida de novo ao vivo.

## Rollback

- 1. Identifique a última release/tag boa (GitHub Releases).
- 2. Restaure o artefato dela (Pages: redeploy do commit da tag;
- serviço: imagem/binário da release) sem tocar dado do usuário.
- 4. Registre causa e correção no CHANGELOG antes de nova release.
- Drill: exercitar este roteiro a cada release maior.

Caminho curto: voltar para a última release boa conhecida,
republicar pelo workflow normal, conferir a página ao vivo e
só então corrigir a causa com calma. Nunca forçar histórico
nem apagar release sem registro.

## Contatos

- Dúvida de uso: abra uma issue com o template de melhoria/bug.
- Vulnerabilidade: siga o SECURITY.md (relato privado).
- Como reportar uma vulnerabilidade
- Não abra issue pública. Reporte em privado:

Mantenedor: Manoel Victor Duarte (conta ManoelVictorD no
GitHub). Vulnerabilidade: seguir o `SECURITY.md` do repo.
A URL do canário de segurança nunca deve ser acessada.
