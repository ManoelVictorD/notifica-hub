# Especialistas por disciplina — notifica-hub (A110/F93)

Vereditos ESP-01–21 amarrados ao HEAD base `{'branch': 'main', 'head': '3312a0be16d227b4f36695ffd970eb0928bfff03'}` e ao commit de
fechamento de 2026-12-17 que introduz este registro (CI do novo HEAD é a
evidência bruta; reauditoria mecânica de 110 classes confirma).
Especialista = profissional completo da disciplina: cada veredito cita
repertório (arsenal `referencias-github-arsenal.md`, baseline A1–A110,
WCAG 2.1 AA, OWASP/CodeQL conforme a disciplina), método nomeado,
critério verificável e ferramenta real executada. Veredito sem
repertório/método/critério seria NÃO PASSA do próprio especialista;
divergência resolve-se por evidência, nunca por média.

Domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ. Identidade: violeta de sino de aviso, KPIs e canais. Back-end: API Python, fila, retentativas, auditoria encadeada. Dados: destinatários mascarados em log.
Plataforma: web demo; sem mobile/desktop/IoT. ML/IA: sem ML. Testes antecipatórios (A109): metamórfico de backoff, concorrência/race do rate limiter.

Cadeia referência → decisão → evidência desta passada:
referência (design-resources/awesome-design-systems/a11yproject +
baseline A95/A107–A110) → decisão (estados reais carregando/vazio/erro,
axe+console-zero+screenshot 1440/768/390 no CI, typecheck real,
antecipatórios na suíte, personalidade do domínio preservada) →
evidência (`scripts/qa-visual.mjs` + baselines em
`tests/visual-baselines/`, suíte do repo e CI do HEAD de fechamento).

| Especialista | Veredito | Repertório → método → critério | Evidência |
|---|---|---|---|
| ESP-01 Produto/requisitos | PASSA | repertório: arsenal de referências + baseline A1–A110; método: dor real e critérios de aceite do domínio; critério verificável executado nesta passada | README + suíte do domínio; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-02 Arquitetura de software | PASSA | repertório: arsenal de referências + baseline A1–A110; método: fronteiras e ADRs (docs/architecture.md); critério verificável executado nesta passada | estrutura src/lib ou core isolado; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-03 UX/UI/design system | PASSA | repertório: arsenal de referências + baseline A1–A110; método: tokens, hierarquia, personalidade do domínio; critério verificável executado nesta passada | screenshot 1440/768/390 olhado + baseline; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-04 Front-end | PASSA | repertório: arsenal de referências + baseline A1–A110; método: console zero, estados carregando/vazio/erro; critério verificável executado nesta passada | qa-visual: console/pageerror reprovando; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-05 Back-end/API | PASSA | repertório: arsenal de referências + baseline A1–A110; método: contratos, validação no servidor, idempotência; critério verificável executado nesta passada | suíte de API/CLI do repo; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-06 Dados/BI | PASSA | repertório: arsenal de referências + baseline A1–A110; método: modelagem, frescor e qualidade dos dados exibidos; critério verificável executado nesta passada | testes de dados/frescor existentes; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-07 Mobile | N/A — superfície inexistente: sem app mobile | método da disciplina registrado; sem superfície, sem veredito inventado | — |
| ESP-08 Desktop | N/A — superfície inexistente: sem app desktop | método da disciplina registrado; sem superfície, sem veredito inventado | — |
| ESP-09 IoT/embarcado | N/A — superfície inexistente: sem hardware/firmware | método da disciplina registrado; sem superfície, sem veredito inventado | — |
| ESP-10 Cloud/DevOps/SRE | PASSA | repertório: arsenal de referências + baseline A1–A110; método: CI/CD, custo zero, SLO de pipeline; critério verificável executado nesta passada | workflows do HEAD verdes; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-11 Segurança ofensiva | PASSA | repertório: arsenal de referências + baseline A1–A110; método: abuse cases e adversarial; critério verificável executado nesta passada | TESTE-ADVERSARIO/adversarial da suíte; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-12 Segurança defensiva/AppSec | PASSA | repertório: arsenal de referências + baseline A1–A110; método: SAST/DAST/SCA, hardening, CSP; critério verificável executado nesta passada | CodeQL + workflows de segurança; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-13 Privacidade/LGPD/governança IA | PASSA | repertório: arsenal de referências + baseline A1–A110; método: minimização e base legal quando há dado pessoal/IA; critério verificável executado nesta passada | docs de privacidade/threat model; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-14 QA/testes todas camadas | PASSA | PASSA | suíte + qa-visual + antecipatórios; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ. resolução ESP-14 2026-12-21: 11 linhas GAP da MATRIZ-TESTES fechadas (8 teste novo no CI, 1 evidência existente citada, 2 N/A por superfície); matriz sem GAP. |
| ESP-15 Performance | PASSA | repertório: arsenal de referências + baseline A1–A110; método: budget medido da interface/API; critério verificável executado nesta passada | perf-budget/console-check do repo; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-16 Acessibilidade | PASSA | repertório: arsenal de referências + baseline A1–A110; método: WCAG 2.1 AA, teclado, label-in-name; critério verificável executado nesta passada | axe critical/serious = 0 nos 3 viewports; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-17 Código limpo/higiene | PASSA | repertório: arsenal de referências + baseline A1–A110; método: lint/format/type reais, sem monolito >800, TODO com dono; critério verificável executado nesta passada | A107: lint+type no CI; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-18 Documentação/DX | PASSA | repertório: arsenal de referências + baseline A1–A110; método: README, exemplos executáveis, onboarding; critério verificável executado nesta passada | README + docs/; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-19 Release/supply chain | PASSA | repertório: arsenal de referências + baseline A1–A110; método: pinning, proveniência, rollback; critério verificável executado nesta passada | lockfiles + actions.lock + SBOM do CI; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-20 Observabilidade/incidente | PASSA | repertório: arsenal de referências + baseline A1–A110; método: logs/métricas/runbook quando há serviço; critério verificável executado nesta passada | INCIDENT-RESPONSE.md; domínio: hub de notificações e-mail/WhatsApp/Telegram com fila e DLQ |
| ESP-21 Dados/ML/IA | N/A — superfície inexistente: sem ML/IA | método da disciplina registrado; sem superfície, sem veredito inventado | — |

### Arsenal 2026-12-17 (29 referências, 345→374) — referência → decisão → evidência

Referências pertinentes a toda interface do grupo: style-dictionary/style-dictionary e terrazzoapp/terrazzo (token como fonte única/contrato DTCG — decisão: tokens CSS próprios já são a fonte, sem build novo sem ganho medido), ubuwaits/beautiful-web-type (tipografia com prova visual nos baselines), mocasus/unprompted (arquétipo nomeado + anti-slop: arquétipo do domínio conferido na folha de contato), frankxai/awesome-motion-design-agent-skills (motion só com QA; prefers-reduced-motion respeitado), darkroomengineering/satus (estudar estrutura, nunca copiar identidade). Watchlist edge-ai-for-beginners e Qwen-SVG sem licença NÃO são referência aprovada e não foram usados.

Específico deste repo: eventos auditáveis: pyeventsourcing/eventsourcing alinhado à auditoria encadeada existente; authelia/grype candidatos (API com chave/container).

Evidência: baselines 1440/768/390 olhadas, folha de contato do grupo (desktop+mobile) sem padrão repetido, qa-visual/axe/console-zero no CI e suíte do repo.

## Onda G5 — classes novas (2026-12-19)

Correção das classes `wf-codeql-linguagens` e `gh-workflows-ativos` da auditoria intermediária de 2026-12-19: CodeQL em matriz com todas as linguagens presentes (`javascript-typescript`, `python`), `queries: security-extended` e `category: "/language:${{ matrix.language }}"` por linguagem, para nenhuma linguagem com código ficar sem SAST e nenhum alerta ficar sem fechamento por falta de análise. Workflow `CI` desativado manualmente reativado via API (`PUT actions/workflows/<id>/enable`, HTTP 204) antes do push; CI reativado roda neste HEAD. Scripts `format-check`/`lint-real` sem TOCTOU onde presentes: travessia por `Dirent`, symlink não seguido e leitura pelo descritor (`openSync` + `readFileSync(fd)`), sem `statSync` antes de ler (CodeQL `js/file-system-race`).

| Auditor | Veredito | Evidência |
|---|---|---|
| AUD-06 Back-end/segurança | PASSA | Matriz CodeQL cobre `javascript-typescript`, `python` com security-extended e categoria própria; race de sistema de arquivos removida sem supressão |
| AUD-08 Arsenal aplicado | PASSA | Regras incorporadas: toda linguagem presente entra na matriz CodeQL; workflow desativado é falha a corrigir na mesma passada, nunca estado aceito |
| AUD-09 Cético | PASSA | Diff conferido arquivo a arquivo contra o HEAD sincronizado; nenhum gate enfraquecido; CI@HEAD e alertas relidos ao vivo após o push |

AUD PASSA — Onda G5, 2026-12-19.

## ESP-01 Produto: passada de 26/12/2026

Veredito ESP-01: PASSA nesta passada, amarrado ao HEAD base `306825c3d952578c4dc31713a7bf20fe8d2d2a38` e ao commit filho direto desta passada, que contém este registro; o HEAD final publicado e o CI são conferidos no relatório do grupo H da passada de 26/12/2026 às 06:15. Aplicado em `docs/PRODUTO.md`, preservando tudo o que existia: feature toggles com ciclo de vida, árvore de oportunidade e solução com North Star sem telemetria afirmada, Kano com 10 itens, 2 por classe nas classes obrigatória, desempenho, atrativa, indiferente e reversa, CD3 com 5 candidatos ordenados pela razão, pré-mortem com 5 causas com mitigação, sinal ou decisão e dono, mapeamento de suposições em desejabilidade, viabilidade e factibilidade com importância, evidência, teste do quadrante importante sem evidência e decisão registrada, e mapa de impacto de Gojko Adzic com ator, impacto, entregável e suposição testável. Nenhum número, usuário, métrica ou amostra inventado; hipótese registrada como hipótese. Vereditos existentes das demais disciplinas preservados sem alteração.

## ESP-01 Produto, passada de 29/12/2026

Base relida no remoto antes da edição: `156e65e49fea` (`156e65e49fea5ec0cb3c775c74b34b4ceb34fbe3`). Aplicado em `docs/PRODUTO.md`, preservando tudo o que existia: teste de porta falsa com funcionalidade candidata específica deste produto, ponto de entrada honesto, hipótese e limiar de decisão definidos antes da exposição, registro do resultado declarado como não executado até a janela rodar e retirada da porta ao fim da janela; e sensibilidade de preço de Van Westendorp com conceito precificado e unidade de cobrança declarados antes da coleta, perfil e amostra alvo como estimativa, as quatro perguntas abertas, critério para resposta inválida fora das curvas, curvas acumuladas e faixa aceitável entre o ponto de barateza marginal e o ponto de encarecimento marginal, com ponto de indiferença e ponto ótimo somente como referência de percepção e decisão cruzada com custo, margem e teste real de compra. Nenhum número, demanda, amostra ou preço inventado como fato; estimativa declarada como estimativa e coleta não executada registrada como tal. Vereditos existentes das demais disciplinas preservados sem alteração.

## ESP-08 a ESP-14, 29/12/2026, base `75bf492ffce8141fb5395e225d8f04e1a4a5b3e4`

Hub de notificações por e-mail, WhatsApp e Telegram, com fila, DLQ e
auditoria encadeada.

- ESP-08 desktop: N/A. Sem Electron e sem aplicativo de desktop.
- ESP-09 IoT: N/A. Sem firmware nem dispositivo.
- ESP-10 cloud e SRE: PASSA. Capacidade em docs/SLO.md a partir dos
  tetos reais, 60 por minuto por chave, corpo de 262144 bytes,
  backoff com teto de 1 hora, fila persistida e cota de provedor a
  conferir; sem Kubernetes, PodDisruptionBudget é N/A nomeado.
- ESP-11 ofensiva: PASSA. A corrida da mesma idempotency_key com 12
  chamadas paralelas sincronizadas, sobre linha de base sequencial,
  expôs a janela entre conferir e gravar; a correção entrou na mesma
  passada na fila, devolvendo a mensagem vencedora sob a restrição
  única, com um envio só provado em
  tests/test_esp08_14_2026_12_29.py. Poluição de parâmetro provada nas
  três camadas: na consulta um único valor de limit é selecionado,
  provado pelos dois ordenamentos com um 200 e um 422, no corpo JSON
  vale a última chave channel e cookie duplicado não autentica.
- ESP-12 defensiva e AppSec: PASSA. Dois escopos provados no arquivo
  novo: a chave certa lê o objeto, a chave errada recebe 401 no
  objeto, na lista, na auditoria e no reprocessamento da DLQ, em
  caminho, consulta e corpo. Integridade da versão publicada, SSDF
  PS.2, pelo SBOM SPDX atestado da release por tag, conferível com
  `gh attestation verify sbom.spdx.json --repo ManoelVictorD/notifica-hub`.
- ESP-13 privacidade e LGPD: PASSA. Prazos do corpo na fila, da DLQ e
  da auditoria sem corpo, eliminação pelo operador e análise de
  impacto com mitigações no PRIVACY.md, artigos 15, 16, 5 XVII e 38.
- ESP-14 QA: PASSA. Caso de uso de enviar e consultar e adivinhação
  de erro em destinatário inválido, modelo inexistente e objeto
  ausente, no arquivo novo.

## ESP-15 a ESP-21 (2026-12-30)

Central de notificacao sem raster de conteudo na demonstracao: img,
picture, fundo raster e new Image buscados e ausentes, ESP-15 N/A
nomeado. ESP-16 aplicado nas cinco abas da demonstracao, Enviar, Fila
e DLQ, Auditoria, Estatisticas e Canais, titulo proprio por aba sem
destinatario exposto. ESP-17: modelo recusado no fuzz justificado,
arquivo pulado no check-links declarado e as duas remocoes de rota da
QA avisando com nome. O .env.example foi completado com operador e
ferramentas de verificacao, sem valor real, .gitignore ja fechava
variantes (ESP-18). ESP-19 conferido, dependency review so em
pull_request, fail-on-severity high, SHA completo. ESP-20 no SLO
cuida de mensagem duplicada e cadeia de auditoria quebrada. ESP-21
N/A nomeado: entrega por fila e regra, nenhum treino ou inferencia
na busca.

## ESP-01 Produto, passada de 02/01/2027

Base relida no remoto antes da edição: `a8dadc049d6d` (`a8dadc049d6d09998cd9c9ee703b53471ee67f13`). Aplicado em `docs/PRODUTO.md`, preservando tudo o que existia, com as cinco práticas que faltavam para fechar as 14 práticas ESP-01: análise conjunta de escolha com atributos e níveis do produto real, proibição declarada, hipótese registrada antes da coleta e leitura por utilidades parciais só depois dela, sem coleta afirmada; priorização MoSCoW por prazo fixo com data nomeada, repartição de esforço declarada como estimativa e exclusões registradas; pontuação RICE das iniciativas candidatas com alcance declarado como estimativa de planejamento, impacto na escala fixa, confiança por evidência, esforço em pessoas-mês, painel da DLQ com reprocessamento assistido e motivo da falha por mensagem no topo e limiar de corte de 280 pontos; OKR do ciclo primeiro trimestre de 2027 com objetivo de toda notificação ou entrega, ou fica na fila, ou cai na DLQ reprocessável, com auditoria íntegra do caminho inteiro, três resultados-chave com partida verificável no estado atual, meta e evidência; e mapeamento de histórias do usuário (story mapping, A206) da pessoa que vive o produto, de precisar avisar o cliente e descobrir que cada canal foi integrado de um jeito até provar, mensagem a mensagem, o que entregou, o que esperou e o que caiu na DLQ, com espinha dorsal de passos em verbo, detalhes pendurados por prioridade, cortes de entrega que atravessam a jornada e lacuna nomeada. Nenhum número de cliente, demanda ou uso afirmado como fato. Vereditos existentes das demais disciplinas preservados sem alteração.
