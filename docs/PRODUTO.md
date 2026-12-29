# Produto — notifica-hub



## Persona
Quem sente a dor que este projeto resolve, no contexto de uso real
descrito no README. Sem persona inventada além do uso documentado.

## Métrica de sucesso
A tarefa principal conclui sem erro e sem vazamento: suíte verde,
console limpo, demonstração abrindo e fluxo principal executável de
ponta a ponta por um usuário novo seguindo o "Como usar".

## Critérios de aceite
- Fluxo principal funciona como documentado, com estados de erro claros.
- Nenhum dado sai do dispositivo/serviço sem necessidade declarada
  (ver PRIVACY.md quando aplicável).
- Acessível por teclado, com foco visível e movimento reduzido.
- Regressão coberta por teste automatizado no CI.

## ESP-01 Produto: práticas vigentes (passada de 26/12/2026)

Registro de produto sem número inventado: hipótese aparece como hipótese, sem amostra, usuário ou métrica afirmada. Medição é local quando existir, sem telemetria de terceiros afirmada.

### Feature toggles com ciclo de vida

Fonte: Hodgson e Fowler, Feature Toggles. Todo toggle admitido tem tipo, dono, prazo ou condição de remoção e teste nos dois estados; experimento só liga com hipótese e métrica de guarda registradas antes.

| Toggle | Tipo | Dono | Remoção | Teste nos dois estados |
|---|---|---|---|---|
| NOTIFICA_DOCS para documentação interativa local | permissão | mantenedor | remover se a documentação interativa deixar de existir | ligado só local e desligado por padrão conferidos |
| NOTIFICA_WORKER_MODE e limites NOTIFICA_MAX_RETRIES | ops | mantenedor | sem remoção, são tetos de operação revisados a cada mudança | retentativa esgotada cai na DLQ nos dois modos |

### Árvore de oportunidade e solução (OST)

North Star (definição registrada, sem telemetria afirmada): notificações enviadas por uma API única com fila, retentativa, DLQ e auditoria verificável, sem mensagem perdida em silêncio. Definição registrada sem telemetria coletada hoje; medição local, sem inventar dado.

Oportunidades a partir da dor real:
- cada aplicativo reimplementa e-mail, WhatsApp e Telegram do zero
- provedor falha e a mensagem some sem registro nem prova
- reenvio por dúvida duplica a mensagem para o cliente
- auditoria adulterada esconde o que foi enviado

Soluções comparadas:

| Solução | Decisão | Motivo |
|---|---|---|
| API única com fila, backoff, DLQ, idempotência e hash chain | adotada | canal, retentativa e prova no mesmo lugar |
| chamada direta ao provedor em cada aplicativo | descartada | repete o problema que o produto resolve |
| fila externa paga como requisito | descartada | quebra o gratuito e o sem servidor externo |

Hipótese e teste de suposição com limiar antes de construir: uma chamada com idempotency_key e auditoria verificável faz o time parar de reimplementar canal por aplicativo. Teste: enviar, falhar o provedor de exemplo e reprocessar da DLQ; limiar hipotético de nenhuma mensagem perdida nem duplicada. Sem amostra coletada.

### Kano (hipótese, sem amostra)

Classificação hipotética com 2 itens por classe nas classes obrigatória, desempenho, atrativa, indiferente e reversa, sem questionário aplicado e sem coeficiente inventado. Regra de decisão: obrigatória incompleta reprova lançamento; indiferente e reversa só permanecem ou são recusadas com a justificativa registrada.

| Funcionalidade | Classe Kano | Justificativa |
|---|---|---|
| fila com retentativa e DLQ reprocessável | obrigatória | mensagem perdida em silêncio é a dor central |
| idempotência pela mesma chave | obrigatória | duplicar envio quebra a confiança |
| auditoria com hash chain só de metadados | desempenho | prova sem guardar o corpo da mensagem |
| três canais na mesma API | desempenho | quanto mais canal coberto, menos reimplementação |
| modelo com variável ausente virando erro 422 | atrativa | erro claro em vez de mensagem quebrada |
| rate limiting com 429 e Retry-After | atrativa | protege a chave e o provedor sem silêncio |
| painel de estatísticas decorativo | indiferente | ajuda pouco além da auditoria; mantido só com custo baixo |
| tema visual da demonstração | indiferente | não decide envio; justificativa registrada |
| guardar o corpo da mensagem na auditoria | reversa | vazaria conteúdo sem necessidade; recusado |
| enviar sem autenticação por chave | reversa | abriria a API para qualquer chamador; recusado |

### CD3: custo de atraso dividido pela duração

Custo de atraso por semana em ordem de grandeza declarada como estimativa de produto, unidade relativa de 1 a 10, sem dado financeiro medido. Duração até resultado utilizável em semanas. Fila ordenada da maior para a menor razão; dependência obrigatória e item de data fixa não são substituídos pela razão.

| Item candidato | Custo de atraso por semana (estimativa) | Duração até utilizável (semanas) | CD3 |
|---|---:|---:|---:|
| guia de provedor WhatsApp configurável com exemplo conferido | 9 | 1 | 9,00 |
| alerta local quando a DLQ recebe item | 8 | 1 | 8,00 |
| reprocessamento em lote da DLQ com filtro por canal | 6 | 2 | 3,00 |
| modelo de boas-vindas editável com prévia | 5 | 2 | 2,50 |
| exportação da auditoria verificada para chamado | 4 | 2 | 2,00 |

### Pré-mortem

Premissa: daqui a um ano o produto fracassou de forma espetacular e pública. Causas plausíveis específicas, cada uma convertida em mitigação, sinal de alerta precoce ou decisão registrada, com dono:

- Causa: provedor muda a API e o canal para em silêncio. Resposta: sinal precoce: DLQ e auditoria mostram a falha; decisão: canal novo entra com teste; dono: mantenedor.
- Causa: retentativa vira tempestade contra o provedor. Resposta: mitigação: backoff exponencial com teto e rate limiting; dono: mantenedor.
- Causa: chave de API vaza e vira envio em nome do dono. Resposta: mitigação: chave em ambiente, só hash em memória e comparação em tempo constante; dono: mantenedor.
- Causa: modelo com variável errada manda mensagem quebrada. Resposta: mitigação: sandbox Jinja2 e variável ausente como erro 422; dono: mantenedor.
- Causa: auditoria cresce e ninguém verifica a cadeia. Resposta: sinal precoce: comando verificar-auditoria na CLI; decisão: verificação entra na rotina do operador; dono: mantenedor.

### Mapeamento de suposições

Cada crença classificada em desejabilidade, viabilidade ou factibilidade e posicionada por importância e evidência observável. O quadrante importante e sem evidência é testado primeiro; opinião sem observação conta como ausência de evidência.

| Suposição | Tipo | Importância | Evidência | Teste do quadrante importante sem evidência | Decisão registrada |
|---|---|---|---|---|---|
| time prefere uma API a reimplementar canal por aplicativo | desejabilidade | alta | baixa | integrar o envio de exemplo e observar o caminho | perseverar se a integração for curta; pivotar o guia se travar |
| DLQ reprocessável é entendida como nada se perde | desejabilidade | alta | baixa | falhar provedor de exemplo e reprocessar | perseverar se recuperar sem duplicar |
| SQLite basta para a fila do porte declarado | viabilidade | média | média | carga sintética local medida | perseverar; declarar limite se saturar |
| hash chain de metadados basta como prova | viabilidade | média | baixa | adulterar registro de exemplo e verificar | perseverar se a quebra for detectada |
| provedor WhatsApp por HTTP cobre o caso do dono | factibilidade | alta | baixa | configurar provedor de exemplo pelo guia | perseverar configurável; documentar limite se faltar |
| operação cabe sem servidor externo | factibilidade | média | média | subir com Docker e enviar de exemplo | perseverar se o começo rápido funcionar como escrito |

### Mapa de impacto

Objetivo mensurável no centro, atores que podem ajudar ou bloquear, impacto como mudança de comportamento observável, entregável ligado a impacto nomeado e suposição testável, sem entrega órfã. Fonte: Gojko Adzic, Impact Mapping. Replanejamento registrado quando o impacto for atingido ou a entrega não mover o comportamento.

Objetivo: notificações enviadas por uma API única com fila, retentativa, DLQ e auditoria verificável, sem mensagem perdida em silêncio.

| Ator | Impacto (comportamento observável) | Entregável | Suposição testável |
|---|---|---|---|
| desenvolvedor do aplicativo | passa a chamar uma API em vez de integrar canal a canal | guia de provedor com exemplo | a integração de exemplo é curta |
| operador | reprocessa a DLQ em vez de caçar mensagem perdida | alerta local de DLQ | o item na DLQ é percebido a tempo |
| dono do negócio | confere a auditoria sem expor o corpo da mensagem | exportação da auditoria verificada | metadado basta para a prova |
| mantenedor | adiciona canal sempre com teste de falha | caso de provedor falhando | o ciclo canal mais teste é curto |

## Teste de porta falsa e sensibilidade de preço, 29/12/2026

### Teste de porta falsa

Funcionalidade candidata, ainda sem demanda provada: webhook de entrega assinado, avisando o aplicativo chamador quando a mensagem for entregue, cair na DLQ ou esgotar as retentativas. Ponto de entrada real, no lugar onde a necessidade aparece: painel de auditoria da demonstração pública, junto ao registro de uma mensagem que falhou, sugerindo disponibilidade sem afirmar que já existe. Hipótese declarada antes de qualquer exposição: quem chama a API quer saber o desfecho sem consultar a auditoria de tempos em tempos. Limiar de decisão definido antes da exposição: construir somente se, numa janela de 14 dias, os pedidos de aviso forem pelo menos 20 e superarem metade dos cliques registrados, com expostos, cliques e pedidos de aviso contados na janela e anotados nesta seção antes de decidir. O clique leva a aviso honesto de que ainda não existe, com pedido de aviso opcional, sem cobrar por algo inexistente e sem coletar dado além do pedido. Registro do resultado: não executado até 29/12/2026, nenhum número de expostos, cliques ou pedidos aparece afirmado; quando a janela rodar, hipótese, limiar, contagens e decisão tomada entram nesta seção. Retirada: a porta sai do lugar de exposição ao fim da janela, construída ou não a funcionalidade, e não fica no ar como promessa.

### Sensibilidade de preço de Van Westendorp

Decisão de preço ainda sem faixa provada. Conceito precificado, declarado antes da coleta: versão hospedada com os três canais configurados, fila, retentativas, DLQ e auditoria imutável operados sem a equipe manter servidor. Unidade de cobrança: reais por mês, por aplicação conectada com volume mensal declarado de mensagens. Perfil de quem responde: desenvolvedor e dono de produto que enviam e-mail, WhatsApp e Telegram a partir do próprio sistema. Tamanho da amostra planejado: estimativa de planejamento: 25 respostas válidas antes de ler qualquer faixa. As quatro perguntas abertas, nesta ordem de leitura: a que preço isso seria barato demais, a ponto de duvidar da qualidade; a que preço seria barato; a que preço seria caro; a que preço seria caro demais para considerar. Resposta fora da ordem crescente entre as quatro conta como inválida, registrada com o motivo e fora das curvas, pelo critério declarado aqui antes da coleta. Com as respostas válidas, as curvas acumuladas das quatro respostas definem a faixa aceitável entre o ponto de barateza marginal e o ponto de encarecimento marginal; o ponto de indiferença e o ponto ótimo entram somente como referência de percepção, nunca como demanda provada. A decisão final cruza a faixa com custo, margem e teste real de compra antes de qualquer preço publicado. Registro: coleta não executada até 29/12/2026; conceito, unidade, perfil e amostra planejada ficam registrados aqui, e respostas inválidas, curvas, os quatro pontos e a decisão tomada entram nesta seção quando a coleta rodar. Nenhum preço, demanda ou resultado fica afirmado sem essa prova.
