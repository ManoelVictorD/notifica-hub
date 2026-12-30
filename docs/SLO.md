# SLO e recuperação — notifica-hub

- **Objetivo:** demonstração/serviço disponível e íntegro; orçamento
  de erro mensal de 1% das verificações de uptime (quando há uptime).
- **Detecção:** workflow de uptime/console do CI; falha abre alerta e
  só fecha com recuperação verificada, nunca por silêncio.
- **Recuperação:** rollback pela release anterior (docs/ROLLBACK.md);
  dado local do usuário não é tocado pela recuperação.
- **Revisão:** SLO e orçamento revistos a cada rotação de especialistas.

## Capacidade da fila e dos canais (29/12/2026)

Demanda sem adivinhar, pelos tetos do desenho: 60 requisições por
minuto por chave no padrão, corpo de até 262144 bytes, retentativa com
backoff exponencial de teto de 1 hora e DLQ para o que esgota as
tentativas. A margem para pico é a fila em SQLite com WAL, que segura
o pedido e entrega no ritmo do canal, e a perda da instância não perde
mensagem enfileirada, porque ela está gravada antes do envio. Cota a
conferir ao hospedar: limite do provedor de cada canal e espaço do
banco com o corpo retido até o envio. Sem Kubernetes neste repo,
orçamento de interrupção de pods é superfície inexistente. O teste de
saturação no limite é a corrida da mesma chave em
tests/test_esp08_14_2026_12_29.py. Revisar ao mudar teto, canal ou
política de retentativa.

## Quando chamar uma pessoa (ESP-20, 2026-12-30)

Acione uma pessoa quando mensagem sair duplicada para destinatarios
reais, a fila travar com envio urgente esperando ou a cadeia de
auditoria quebrar, desde que quem recebe possa pausar o worker,
segurar a fila ou revogar a chave do canal. Os tres requisitos
juntos: relogio correndo, alavanca na mao e estrago visivel. Falha de
um canal com retentativa funcionando e registro integro fica em
metrica e log, sem chamado.
