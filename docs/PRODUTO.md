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

## Escolha, prazo, pontuação, metas e jornada, 02/01/2027

### Análise conjunta de escolha

Decisão que esta análise sustenta: montar a camada única de notificações mantida sem adivinhar o que o desenvolvedor valoriza entre canal novo, fila com DLQ, auditoria e forma de implantação. Em vez de perguntar atributo por atributo, a pessoa escolhe entre perfis completos combinados, e a troca aceita em cada escolha revela o peso de cada atributo.
Quem escolhe: desenvolvedor e equipe de produto que hoje reimplementam e-mail, WhatsApp e Telegram em cada aplicativo e perdem mensagem quando o provedor falha. Só entra na amostra quem vive a situação descrita, com triagem registrada junto das respostas.
Atributos e níveis, tirados do produto real e das candidatas registradas neste documento:

- canais atendidos: e-mail, WhatsApp e Telegram numa API só, com SMS no roteiro; ou só e-mail e Telegram; ou um canal por integração separada.
- garantia de entrega: fila com retentativas, DLQ reprocessável e idempotência; ou retentativa simples sem DLQ; ou envio direto sem fila.
- prova do que aconteceu: auditoria imutável com cadeia de hashes e destinatário mascarado; ou registro comum de envios; ou nenhum registro.
- forma de implantação: FastAPI com SQLite no próprio servidor, com Docker; ou só serviço hospedado; ou biblioteca embutida em cada aplicativo.
- preço por volume de mensagens: menor, intermediário ou maior dentro da faixa que a coleta de sensibilidade de preço indicar, sem valor fechado antes dela.

Proibição declarada antes de montar os perfis: nenhum perfil grava o corpo da mensagem na auditoria, guarda chave de API em claro ou envia sem autenticação, porque a camada que avisa todo mundo não pode virar o vazamento de todo mundo. Combinação proibida não entra em perfil nenhum, nem para testar limite.
Tarefa de escolha: em cada tarefa, dois ou três perfis completos lado a lado, mais a opção de não escolher nenhum. Estimativa de planejamento: 12 tarefas por pessoa, ordem dos perfis variando entre pessoas e perfil repetido de conferência no meio, sem aviso.
Hipótese declarada antes da coleta: fila com DLQ e auditoria que prova a tentativa pesam mais que canal novo, e idempotência é obrigação de quem cobra ou avisa pagamento. Hipótese é aposta registrada, não resultado.
Amostra alvo: estimativa de planejamento de 20 pessoas válidas do perfil acima, antes de ler qualquer utilidade. Não é contagem de gente já ouvida.
Leitura, só depois da coleta: utilidades parciais por nível e importância relativa de cada atributo, com a incerteza declarada ao lado. Simulação de perfil novo só dentro dos níveis testados, nunca extrapolando nível que ninguém escolheu. A decisão final cruza utilidade e importância com o custo de construir e manter cada nível e com teste real de uso ou de compra, porque escolha declarada em tarefa não é compra.
Registro: análise não executada até 02/01/2027, sem coleta, sem respondente e sem utilidade calculada. Nenhum número de demanda, preferência ou preço é afirmado aqui. Quando a coleta rodar, amostra real, tarefas aplicadas, utilidades parciais, importância relativa, simulações dentro dos níveis testados e a decisão tomada entram nesta seção, e a hipótese acima é conferida contra o resultado.

### Priorização MoSCoW por prazo fixo

Prazo fechado nomeado: a primeira versão pública utilizável da API de notificações fechada em quatro semanas contadas da abertura do ciclo de entrega. A data não se move quando o trabalho aperta; quem cede é o escopo, rebaixando ou cortando requisito pelas categorias abaixo. Nenhuma data de cliente, demanda, usuário, métrica ou preço é afirmada como fato: o marco é do próprio produto e a classificação vale para esse prazo.
Repartição do esforço do prazo, como estimativa de planejamento: Must Have com 55 por cento, no teto de sessenta por cento ou abaixo dele; Should Have com 25 por cento; Could Have com 20 por cento, em torno de vinte por cento como contingência que absorve atraso sem tocar no núcleo. Must Have só entra quando, sem o item, a entrega perde o sentido ou fica ilegal, insegura ou inviável.

#### Must Have, sem o qual a entrega não sai neste prazo

- envio por e-mail, WhatsApp e Telegram numa chamada só, com modelo e variáveis conferidas: sem os três canais na mesma API, cada aplicativo volta a integrar um por um.
- fila com retentativas em espera crescente e DLQ reprocessável quando esgotar: provedor fora do ar não pode significar mensagem perdida sem registro.
- auditoria imutável com cadeia de hashes, só metadados e destinatário mascarado: sem prova íntegra, ninguém sabe se o aviso de pagamento saiu.

#### Should Have, importante e cortável se o prazo apertar

- idempotência pela chave do pedido, nunca gerando dois envios iguais: cobrança duplicada por retentativa do cliente é o erro que queima a confiança.
- modelos em sandbox com variável ausente virando erro 422, nunca silêncio: mensagem com lacuna no nome do cliente não pode sair como se estivesse certa.

#### Could Have, contingência em torno de vinte por cento do esforço

- painel de observabilidade com fila, auditoria, estatísticas e canais: ajuda a operar e demonstrar, depois do núcleo de entrega pronto.
- limite de taxa por chave com resposta 429 e tempo de espera declarado: protege o provedor e o bolso, e entra com folga no prazo.

#### Won't Have this time, exclusão registrada para este prazo

- armazenamento do corpo das mensagens para consulta posterior: guardar conteúdo de aviso alheio cria risco sem necessidade de operação.
- envio sem autenticação ou com chave em texto claro no banco: porta aberta de envio vira máquina de spam na mão de terceiro.

Item novo que aparecer no meio do prazo entra na fila e não empurra a data: quem cede é o escopo, nunca o prazo nomeado acima. Mudança de categoria só com registro datado nesta seção e motivo escrito, para a exclusão registrada não voltar por conversa informal.

### Pontuação RICE das iniciativas candidatas

Mensagem perdida em silêncio é o defeito que ninguém percebe até o cliente reclamar. As candidatas foram ordenadas por nenhuma notificação sumir sem deixar rastro e caminho de volta.

Período nomeado: primeiro trimestre de 2027. Alcance em instalações estimadas no cenário de planejamento: número declarado como estimativa de planejamento para comparar candidatas, nunca métrica de usuário, demanda ou receita afirmada como fato, porque não há medição de uso registrada neste documento. Impacto por pessoa na escala fixa de 3 maciço, 2 alto, 1 médio, 0,5 baixo e 0,25 mínimo. Confiança em 100, 80 ou 50 por cento conforme a evidência da estimativa. Esforço total de produto, design e engenharia em pessoas-mês, com mínimo de meio mês. Fórmula refeita em cada linha: pontuação igual a alcance vezes impacto vezes confiança, dividido pelo esforço.

| Iniciativa candidata | Alcance estimado | Impacto | Confiança | Esforço em pessoas-mês | Pontuação RICE |
|---|---|---|---|---|---|
| painel da DLQ com reprocessamento assistido e motivo da falha por mensagem | 600 | 2 | 80 por cento | 1 | 960 |
| agendamento de envio com janela e fuso declarados por mensagem | 650 | 1 | 80 por cento | 1 | 520 |
| confirmação de entrega do provedor registrada na auditoria, canal a canal | 700 | 2 | 50 por cento | 1,5 | 466,7 |
| pacotes de integração para Python e Node com idempotência pronta | 500 | 1 | 80 por cento | 1 | 400 |
| canal de SMS com o mesmo desenho de fila, DLQ e auditoria | 800 | 1 | 80 por cento | 2 | 320 |

Motivo de cada estimativa, na mesma ordem da tabela:

- painel da DLQ com reprocessamento assistido e motivo da falha por mensagem: DLQ que ninguém enxerga vira cemitério de aviso importante.
- agendamento de envio com janela e fuso declarados por mensagem: lembrete de pagamento na hora errada é quase tão ruim quanto nenhum.
- confirmação de entrega do provedor registrada na auditoria, canal a canal: aceito pelo provedor não é entregue ao destinatário, e a diferença importa.
- pacotes de integração para Python e Node com idempotência pronta: fricção de integração é onde cada aplicativo volta a fazer do seu jeito.
- canal de SMS com o mesmo desenho de fila, DLQ e auditoria: completa o trio de canais onde WhatsApp não alcança, com custo de provedor.

Ordenação resultante: 1º painel da DLQ com reprocessamento assistido e motivo da falha por mensagem (960); 2º agendamento de envio com janela e fuso declarados por mensagem (520); 3º confirmação de entrega do provedor registrada na auditoria, canal a canal (466,7); 4º pacotes de integração para Python e Node com idempotência pronta (400); 5º canal de SMS com o mesmo desenho de fila, DLQ e auditoria (320). Limiar de corte deste ciclo: pontuação de 280 ou mais entra no próximo ciclo, o que seleciona 5 de 5 candidatas; abaixo do limiar, a iniciativa fica na fila e só sobe com estimativa nova registrada. A ordem não é regra rígida diante de dependência obrigatória ou item indispensável: item fora da ordem exige motivo escrito e datado nesta seção, e a tabela é reavaliada quando qualquer estimativa mudar.

### OKR do ciclo

O rumo do ciclo é nenhuma mensagem sumir: ou entrega, ou espera na fila, ou cai na DLQ com motivo, sempre com prova. Canal novo com perda silenciosa reprova o objetivo.

Ciclo declarado: primeiro trimestre de 2027. Objetivo qualitativo: toda notificação ou entrega, ou fica na fila, ou cai na DLQ reprocessável, com auditoria íntegra do caminho inteiro.
Resultados-chave mensuráveis, cada um com valor de partida verificável no estado atual do produto, meta do ciclo e evidência fácil de conferir. Nenhum cliente, demanda ou métrica de uso é inventado como fato: partida é o que o repositório mostra hoje e meta é compromisso de produto, não promessa a terceiro.

- Resultado-chave 1: canais com fila, retentativas e DLQ provados em cenário de provedor fora do ar. Partida: 3 canais existentes, e-mail, WhatsApp e Telegram, com espera crescente até o teto de 1 hora. Meta: 3 de 3 canais provados com provedor simulado falhando e voltando. Evidência: cenários versionados com o destino final de cada mensagem.
- Resultado-chave 2: modelos padrão com variável ausente recusada antes do envio. Partida: 4 modelos padrão, boas-vindas, código de verificação, lembrete de pagamento e aviso geral. Meta: 8 modelos com a recusa provada um a um. Evidência: testes de modelo executados no CI com o erro 422 esperado.
- Resultado-chave 3: registros de auditoria com corpo de mensagem ou destinatário sem máscara. Partida: auditoria só de metadados, com destinatário mascarado e cadeia de hashes. Meta: 0 registros com corpo ou destinatário aberto na verificação da cadeia. Evidência: comando de verificação da auditoria sobre a base de cenários.

Conferência ao longo do ciclo registrada e datada nesta seção, sem transformar a lista em lista de tarefas: resultado-chave descreve resultado, não atividade. Ao fim do ciclo, nota de 0 a 1 por resultado a partir da evidência, com média em torno de 0,6 a 0,7 tratada como sinal de ambição saudável e nota cheia repetida tratada como meta pouco ambiciosa para o ciclo seguinte. A nota nunca avalia pessoa.

### Mapeamento de histórias do usuário (story mapping, A206)

Pessoa da história: desenvolvedor de um sistema de cobrança que precisa avisar vencimento sem perder nenhum aviso. Começo nomeado: precisar avisar o cliente e descobrir que cada canal foi integrado de um jeito. Fim nomeado: provar, mensagem a mensagem, o que entregou, o que esperou e o que caiu na DLQ. A espinha dorsal abaixo conta os passos na ordem em que a pessoa os vive, da esquerda para a direita, cada passo com frase curta de verbo e não nome de funcionalidade. Os detalhes pendurados em cada passo vão de cima para baixo, do indispensável ao refinamento, e os cortes horizontais formam fatias de entrega que atravessam a jornada inteira em vez de entregar uma parte perfeita com o resto faltando.

1. Chamar a API uma vez:
   - escolher canal, modelo e variáveis.
   - mandar a chave de idempotência do pedido.
2. Acompanhar a fila:
   - ver a mensagem esperando com retentativa marcada.
   - entender a espera crescente até o teto.
3. Tratar a falha do provedor:
   - ver a mensagem cair na DLQ com o motivo.
   - reprocessar quando o provedor voltar.
4. Provar o que aconteceu:
   - verificar a cadeia de hashes da auditoria.
   - mostrar o destinatário mascarado sem expor o corpo.
5. Operar sem susto:
   - olhar estatísticas por canal.
   - respeitar o limite de taxa com o tempo de espera declarado.

Cortes de entrega, do esqueleto que anda ao refinamento:
- Esqueleto que anda: enviar pelos três canais com fila e auditoria, provando o caminho de uma mensagem.
- Fatia seguinte: DLQ reprocessável, idempotência e modelos com variável conferida.
- Fatia posterior: confirmação de entrega do provedor, agendamento e painel da DLQ.

Lacuna nomeada no mapa: a confirmação de entrega do provedor ainda não volta para a auditoria; aceito e entregue seguem confundidos. Lacuna escrita é trabalho visível na fila, nunca passo escondido da jornada. Quando um passo mudar de lugar ou uma fatia for cortada, o mapa é atualizado nesta seção com data e motivo, e a fatia entregue continua atravessando a história do começo ao fim.
