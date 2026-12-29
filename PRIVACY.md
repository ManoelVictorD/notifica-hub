# Privacidade — notifica-hub

- **Telemetria de terceiros: nenhuma.** Sem analytics, pixel ou fonte
  externa rastreável na demonstração.
- **Dado local fica local.** O que a interface guarda no navegador
  (localStorage/IndexedDB, quando usa) serve só ao funcionamento no
  próprio dispositivo, com expiração e caminho de apagar/exportar na
  própria interface quando há dado do usuário.
- **Minimização:** só o campo necessário à tarefa; nada de CPF, senha
  ou dado sensível em log, URL ou armazenamento em claro.
- **Base legal e finalidade:** execução da tarefa pedida pelo usuário;
  nenhum compartilhamento com terceiros além do serviço que o próprio
  usuário configurar explicitamente.
- **Direitos:** apagar os dados locais do navegador encerra o
  tratamento local; dúvidas pelo canal do SECURITY.md.

## Mensagem, fila e auditoria: prazos e impacto (29/12/2026)

O corpo da mensagem fica no banco local do operador enquanto a
mensagem estiver na fila, em retentativa ou na DLQ, porque sem corpo
não há reenvio nem reprocessamento; enviada e encerrada a finalidade,
a retenção passa a ser decisão do operador sobre o próprio banco, com
eliminação ao apagar os registros ou o arquivo do banco, incluindo as
cópias nos backups dele no ciclo desses backups. A auditoria guarda só
metadados com destinatário mascarado, nunca o corpo, e existe para
provar o que foi enviado; o prazo dela acompanha o prazo de prova que
o operador precisa manter, sem conservação por hipótese do artigo 16
declarada pelo programa. Impacto, artigos 5, XVII, e 38: destinatário
e conteúdo podem ser dado pessoal e até código de verificação, e o
risco alto é vazamento ou envio duplicado; as mitigações são chave de
API com hash, limite por minuto, idempotência por chave, auditoria
encadeada por hash sem corpo e canal configurado pelo operador. Sem
essas medidas o risco seria alto; com elas, não resta operação de alto
risco a relatar, e hospedar para terceiros ou guardar corpo após o
envio por prazo longo exigiria relatório de impacto próprio.
