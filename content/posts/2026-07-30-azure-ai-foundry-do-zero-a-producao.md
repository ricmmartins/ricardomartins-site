---
title: "Microsoft Foundry (antigo Azure AI Foundry): do zero à produção"
slug: azure-ai-foundry-do-zero-a-producao
aliases:
  - "/azure-ai-foundry/"
  - "/azure-ai-foundry-zero-to-production/"
  - /azure-ai-foundry-do-zero-a-producao/
description: "O que eu cubro quando um cliente pergunta como ir do playground à produção com Microsoft Foundry (antigo Azure AI Foundry): seleção de modelo, Standard vs Priority vs PTU, arquitetura spillover, APIM como AI Gateway, e checklist de produção."
date: 2026-07-30
lastmod: 2026-12-30T16:00:00-05:00
categories:
  - Azure
  - AI
tags:
  - azure-ai-foundry
  - openai
  - ptu
  - provisioned-throughput
  - priority-processing
  - apim
  - ai-gateway
  - producao
translationKey: "azure-ai-foundry-zero-to-production"
---

*O que eu cubro quando um cliente pergunta "queremos construir aplicações com IA no Azure, por onde começamos?"*

> **TL;DR:** Microsoft Foundry, o novo nome do Azure AI Foundry, é a plataforma unificada para aplicações de IA no Azure. Comece com Standard PAYGO, use Priority Processing de forma seletiva quando latência importa mas o tráfego é variável, e migre a carga base previsível para PTU quando você precisar de latência consistente ou quando a conta de break-even fechar. Use o [ptucalc.com](https://ptucalc.com) ([código no GitHub](https://github.com/ricmmartins/azureptucalc)) para modelar custos antes de comprometer.

*Este guia é para times de engenharia migrando de protótipo para produção no Microsoft Foundry. Se você ainda está avaliando se Foundry é a plataforma certa, comece em [ai.azure.com](https://ai.azure.com).*

---

## O ponto de partida

Algumas semanas atrás, tive uma conversa com um time de engenharia que estava pronto para construir sua primeira aplicação com IA no Azure. Tinham experimentado com ChatGPT, prototipado com a API da OpenAI diretamente, e agora precisavam entender: *como saímos do playground para produção em escala enterprise?*

Essa conversa virou um workshop, o workshop virou material estruturado, e agora estou transformando em guia. As perguntas que eles fizeram são as mesmas que ouço de todo time fazendo essa transição.

## O que é o Microsoft Foundry?

O [Microsoft Foundry](https://ai.azure.com), que se chamava Azure AI Foundry, é a plataforma unificada para construir, deployar e operar aplicações de IA no Azure. Pense nele como o control plane de tudo que é IA no seu ambiente Azure:

- Catálogo de Modelos: acesso a 1.900+ modelos (OpenAI, Meta Llama, Mistral, Cohere, Phi, entre outros)
- Prompt Engineering: playground e ferramentas de avaliação. O prompt flow será aposentado em 20 de abril de 2027, então não comece projeto novo nele. O caminho indicado é o Microsoft Agent Framework
- Opções de Deploy: processamento Standard e Priority por token, Provisioned Throughput (PTU), Global/Data Zone routing
- Segurança e Governança: filtros de conteúdo, red teaming, monitoramento de modelos
- Framework de Agentes: agentes multi-step com tool-calling, code interpreter, file search

Foundry não é "mais um serviço Azure." É a camada que amarra modelos, dados, compute e governança numa superfície de desenvolvimento só.

## As decisões que você vai enfrentar

Todo time construindo no Foundry bate nas mesmas perguntas, mais ou menos na mesma ordem.

### 1. Seleção de modelo

O cenário de modelos em dezembro de 2026:

| Modelo | Melhor para | Trade-off |
|--------|------------|-----------|
| **GPT-6.x (astra, sol)** | Orquestração, raciocínio complexo, agentes multi-step | Maior capacidade, maior custo |
| **gpt-5.4** | Mesmo papel, para quem não tem quota de GPT-6 (alguns tiers precisam pedir) | Aposentadoria em setembro de 2027 |
| **gpt-5.4-mini, gpt-6-luna** | Classificação, extração, sumarização | Mais barato por token. Valide a qualidade com seus dados |
| **GPT-4o, GPT-4.1** | Só o que já está rodando | Saem em 14 de abril de 2027 (o gpt-4o 2024-05-13 sai antes, em 14 de janeiro) |
| **Open-weight (Llama, Mistral, Phi)** | Fine-tuning, on-prem, controle do runtime | Você opera a GPU. No serverless, confira a data: Phi-4 sai em 17 de janeiro de 2027 e Llama 3.3 70B em 3 de fevereiro |

**Minha recomendação para workloads agênticos:** um modelo grande no orquestrador, um pequeno nas sub-tarefas (classificação, extração, formatação) e fine-tuning só onde o modelo pequeno falhar nos seus testes. Nos modelos GPT-6, use a Responses API. Alguns deles não aceitam function tools na Chat Completions, e outros só aceitam com `reasoning_effort` em `none`.

### 2. Ciclo de vida dos modelos

Um modelo no Foundry passa por Preview, GA, Legacy, Deprecated e Retired. Nem todos passam por todas as fases.

O que importa na prática:
- GA tem uma data de aposentadoria publicada. O gpt-5.4 saiu em março de 2026 e se aposenta em setembro de 2027. Trabalhe com a data do modelo, não com uma média.
- Legacy significa que um substituto está disponível. Comece a planejar migração.
- Deprecated fecha o modelo para clientes novos. Quem já usa continua até a data de aposentadoria.
- Retired é o fim. A API retorna 410 Gone e seu sistema para.

O detalhe crítico: em Provisioned Throughput (PTU), a migração de modelo NÃO é automática. Você escolhe entre atualizar o mesmo deployment, que leva de 20 a 30 minutos sem downtime, ou subir o novo modelo ao lado e virar o tráfego aos poucos. O segundo é mais seguro quando há capacidade, porque dá pra voltar atrás.

Em Standard e Global Standard, quem decide é a propriedade `versionUpgradeOption` do deployment:

| Valor | O que acontece |
|---|---|
| `OnceNewDefaultVersionAvailable` | Atualiza quando sai uma nova versão padrão |
| `OnceCurrentVersionExpired` | Atualiza só quando a versão atual se aposenta |
| `NoAutoUpgrade` | Nunca atualiza. Na aposentadoria, o deployment para |

Para produção, `OnceCurrentVersionExpired` é um bom padrão: a versão não muda sem você saber e, se o time perder o prazo, o sistema não cai. Confira o que está configurado hoje.

Minha recomendação: crie um processo de model governance. Monitore Azure Updates, mantenha testes automatizados de qualidade por modelo, e comece o planejamento de migração com pelo menos 60 dias de antecedência.

![Ciclo de vida dos modelos no Microsoft Foundry](/img/foundry-model-lifecycle.svg)

### 3. Tipo de deploy: Standard, Priority ou PTU

A maioria dos times complica isso mais do que precisa. A regra é simples:

![Árvore de decisão: Standard, Priority Processing ou PTU](/img/foundry-paygo-vs-ptu.svg)

**Comece com PAYGO** quando:
- Está em desenvolvimento/teste
- Tráfego é imprevisível ou com picos esporádicos
- Ainda está descobrindo quais modelos vai usar a longo prazo

**Adicione Priority Processing** quando:
- O workload é interativo e sensível à latência
- O tráfego é variável ou concentrado no horário comercial
- Você quer metas de latência por modelo sem reservar capacidade PTU

**Migre para PTU** quando:
- Precisa de latência consistente e capacidade só sua
- O tráfego de produção é previsível
- A utilização média paga a reserva (a conta está na seção 6)

### 4. Onde Priority Processing se encaixa

O [Priority Processing](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/priority-processing) fica no meio do caminho entre Standard PAYGO e PTU. A cobrança continua sendo por token e não exige reserva, mas requests elegíveis são atendidos por um service tier prioritário com uma meta de latência definida para cada modelo. Você pode habilitá-lo para todo um deployment Global Standard ou US Data Zone Standard, ou selecionar por request com `service_tier: "priority"`.

O benefício é direto: latência baixa mais consistente para agentes, copilots e outros caminhos críticos sem pagar por capacidade dedicada durante períodos ociosos. Um padrão útil é reservar Priority Processing para requests em que o usuário está esperando a resposta, mantendo sumarização, extração e avaliação em background no Standard. Para tráfego previsível e contínuo, PTU continua sendo a melhor escolha de capacidade, e de custo se a utilização média for alta.

Priority não é capacidade reservada. O Azure pode processar um request no tier Standard durante picos, em requests de long context para alguns modelos ou quando o tráfego aumenta mais de 50% em tokens por minuto em menos de 15 minutos. Nesse caso, a resposta informa `service_tier: "default"` e a cobrança usa a tarifa Standard. Monitore `ServiceTierRequest` e `ServiceTierResponse` no Azure Monitor para comparar o tier solicitado com o que realmente processou cada request.

> **Regra prática:** Standard para tráfego geral e flexível, Priority para picos sensíveis à latência e PTU para throughput base previsível. Muitos sistemas em produção vão usar os três.

### 5. Como PTU funciona na prática

Cada PTU entrega uma quantidade de tokens de **input** por minuto. Output pesa mais, e o peso muda por modelo:

| Modelo | Input TPM por PTU | 1 token de output conta como |
|---|---|---|
| gpt-5.4 | 2.400 | 6 |
| gpt-5.4-mini | 7.900 | 6 |
| gpt-5-mini | 23.750 | 8 |
| gpt-4.1 | 3.000 | 4 |

A conta de dimensionamento fica assim:

```
TPM normalizado = input × (1 - taxa de cache) + output × peso
PTUs = TPM normalizado / input TPM por PTU
```

Exemplo com gpt-5.4-mini: 600.000 tokens de input por minuto, metade em cache, e 60.000 de output. São 300.000 + 360.000 = 660.000 TPM normalizados, ou 84 PTUs. Arredonde para o incremento do modelo, que é 5 no Global (mínimo de 15). Dá 85.

O desconto de 100% no cache vale para os modelos anteriores ao GPT-6. Confira a tabela do modelo que você vai usar.

Passou da capacidade, a API devolve 429 na hora, com `retry-after-ms` dizendo quanto esperar. Não há fila.

### 6. A matemática de custo (aqui fica interessante)

Preço de tabela por PTU, em dólar, East US 2, dezembro de 2026:

| Tipo de deploy | Por hora | Reserva de 1 mês | Reserva de 1 ano |
|---|---|---|---|
| Global | $1.00 (~$730/mês) | $260/mês | $2.652/ano (~$221/mês) |
| Data Zone | $1.10 (~$803/mês) | $286/mês | $2.916/ano (~$243/mês) |
| Regional | $2.00 (~$1.460/mês) | $286/mês | $2.916/ano (~$243/mês) |

Regional por hora custa o dobro do Global, mas a reserva sai quase igual. E sem reserva, PTU é caro.

Agora o break-even. Um PTU de gpt-5.4-mini rodando a 100% o mês inteiro processa uns 346 milhões de tokens normalizados. No Global Standard, a $0,75 por milhão, isso custaria uns $260. Então, no Global:

- **Por hora ($730):** nunca empata com o Standard.
- **Reserva de 1 mês ($260):** empata perto de 100% de utilização média.
- **Reserva de 1 ano ($221):** empata perto de 85%.

Com gpt-5.4 e gpt-4.1 o resultado é praticamente o mesmo. É média de 24 horas por dia, sete dias por semana. Um app de horário comercial não chega perto. O cache melhora o lado do PTU, porque no Standard o token em cache ainda paga 10% do preço.

Ou seja, a preço de tabela você compra PTU por latência e capacidade. Economia é bônus de quem mantém o deployment ocupado. Crie o deployment antes de comprar a reserva: ela é só desconto e não garante capacidade.

> ⚠️ Esses são preços de referência de dezembro de 2026. Rates negociados em EA/MCA podem diferir. Sempre valide contra seu contrato específico.

Eu criei o [ptucalc.com](https://ptucalc.com) exatamente para esse cálculo. É open source. Coloque seus padrões de uso e ele mostra o tier e a quantidade de PTU ideal.

### 7. Arquitetura spillover

O padrão que recomendo para produção:

![Arquitetura Spillover](/img/foundry-spillover-architecture.svg)

Configure seu deployment com PTU como primário e PAYGO como spillover:
- Latência consistente para seu tráfego base (PTU)
- Menos requests recusados durante picos (PAYGO absorve overflow)
- Otimização de custo (PTU para steady-state, PAYGO só para picos)

Isso se configura no deployment, com a propriedade `spilloverDeploymentName`, ou por request, com o header `x-ms-spillover-deployment`. Sem mudança de código no primeiro caso. Duas condições: o deployment Standard precisa estar no mesmo recurso Foundry e usar o mesmo modelo e versão.

PAYGO tem teto, que é a sua quota de TPM. Dimensione essa quota para o pico, senão o spillover também devolve 429. O header `x-ms-spillover-from-deployment` na resposta mostra quais requests transbordaram.

## Parte 2: hardening para produção

Tudo acima coloca seu sistema rodando. As seções abaixo colocam rodando com segurança, escala e governança.

## APIM como AI Gateway

Para qualquer workload de IA em produção, recomendo colocar o Azure API Management (APIM) entre suas aplicações e os modelos. O APIM atua como AI Gateway centralizado com seis capacidades num ponto só, na frente de todos os seus recursos Foundry:

- Load balancing: distribuição round-robin, weighted ou por prioridade entre múltiplos backends PTU/PAYGO. Habilita DR e distribuição de capacidade entre regiões.
- Rate limiting por token: diferente do rate limiting tradicional por request, o APIM conta tokens reais consumidos. Um request que usa 10.000 tokens tem peso diferente de um que usa 100. Muito mais justo para controle de consumo.
- Circuit breaker: você configura a regra no backend (por exemplo, abrir com 429 e respeitar o `Retry-After`) e coloca os backends num pool com prioridade. Com o circuito aberto, o tráfego vai para o próximo grupo. O request que levou o 429 não é refeito sozinho, então inclua uma policy `retry`. O tier Consumption não suporta circuit breaker.
- Semantic caching: cache de respostas por similaridade semântica do prompt. Se alguém perguntou algo parecido nos últimos N minutos, retorna do cache. Reduz custo e latência para perguntas recorrentes. Cuidado com resposta que depende de quem pergunta: separe o cache por usuário ou tenant com `vary-by`, ou um cliente pode receber a resposta de outro.
- Token tracking: métricas de consumo por app, por time, por usuário. Emite para Azure Monitor. Essencial para chargeback quando múltiplos times compartilham os mesmos modelos.
- Content safety: políticas no gateway que bloqueiam inputs maliciosos antes de chegarem ao modelo. Defesa em profundidade em cima dos filtros de conteúdo do Foundry.

O padrão: suas aplicações e agentes chamam o APIM, não o modelo diretamente. O APIM roteia, controla, monitora e protege.

![APIM como AI Gateway](/img/foundry-apim-gateway.svg)

## Arquitetura de referência para workloads agênticos

Para times construindo sistemas multi-agente, esta é a arquitetura de referência que recomendo:

1. Camada de orquestração: um agente principal (tipicamente usando o modelo com melhor tool-calling disponível, hoje a linha GPT-6) que coordena sub-agentes, mantém estado da conversa, e decide a próxima ação.
2. Camada de agentes especializados: cada agente otimizado para uma tarefa usando o modelo certo. Extração de dados num modelo pequeno, compliance num modelo de raciocínio, UX num modelo intermediário. Modelos diferentes para tarefas diferentes, otimizando custo e qualidade.
3. Camada de gateway (APIM): fica entre agentes e modelos. Cada agente tem rate limits diferentes, rotas para modelos diferentes, e o circuit breaker protege contra throttling. É onde você centraliza governança.
4. Camada de modelos (Foundry): múltiplos deployments com PTU para carga base e PAYGO para burst. Multi-região para DR. O spillover nativo cobre o transbordo dentro do mesmo recurso. O APIM cobre a troca entre recursos e regiões. Escolha um dono para cada caso, ou os dois vão tentar tratar o mesmo 429.

![Arquitetura de referência para agentes: 4 camadas](/img/foundry-agentic-architecture.svg)

O ponto chave: agentes nunca chamam modelos diretamente. Sempre passam pelo gateway. Se um agente mal-comportado começa a consumir tokens demais, você corta no gateway sem mexer no código do agente.

> Se você roda Azure SRE Agent junto com seus workloads de IA, o [skill 08 (AI Foundry & OpenAI Posture)](https://github.com/ricmmartins/azure-sre-agent-skills/blob/main/skills/08-ai-foundry-openai-posture/SKILL.md) audita seu deploy do Foundry contra esses padrões de arquitetura de forma agendada. Veja meu post complementar: [Skills customizados para Azure SRE Agent](/azure-sre-agent-skills-proativos/).

## Anti-patterns para evitar

Esses são erros que eu vejo repetidamente em produção. A maioria parece óbvia depois que alguém aponta, mas acontecem o tempo todo:

| Não faça isso | Faça assim | Impacto se ignorar |
|---|---|---|
| API keys no código | Managed Identity + Key Vault | Credential leak, billing attack |
| Um endpoint para tudo | APIM Gateway + routing por app | Noisy neighbor, sem visibilidade |
| Provisionar para o pico | Spillover (PTU base + PAYGO burst) | Capacidade ociosa fora do pico |
| Ignorar model lifecycle | Pipeline de teste + plano de migração | 410 Gone em produção, outage |
| max_tokens alto demais ou ausente | Calcular max_tokens por use case | Menos requests simultâneos no PTU |
| Retry sem backoff | Exponential backoff + jitter | Retry storm, 429 cascading |

O max_tokens é sutil. No PTU, quando o request chega, o Azure estima o custo com tokens de input MAIS o `max_tokens` que você pediu. Quando termina, corrige com o valor real. A diferença volta, mas só no fim. Enquanto a resposta está sendo gerada, um limite de 4.096 para uma resposta típica de 200 segura capacidade que ninguém usa e provoca 429 antes da hora. O [ptucalc.com](https://ptucalc.com) ajuda a dimensionar.

Em modelo de raciocínio o parâmetro é `max_completion_tokens` e ele inclui os tokens de raciocínio. Apertar demais corta a resposta antes de ela começar.

## Checklist de produção

O que eu verifico antes de qualquer cliente ir para produção:

### Segurança e rede
- [ ] Private endpoints configurados (sem exposição pública)
- [ ] Managed Identity para autenticação (sem API keys no código)
- [ ] Filtros de Content Safety ajustados (não só defaults)
- [ ] VNet integration se necessário por compliance
- [ ] Residência de dados: região do deployment == requisitos de dados
- [ ] APIM como AI Gateway (sem acesso direto ao modelo pelas aplicações)

### Confiabilidade
- [ ] Deploy multi-região (primary + failover)
- [ ] Retry logic com exponential backoff e jitter
- [ ] Circuit breaker para dependências downstream
- [ ] Health probes e monitoramento de disponibilidade
- [ ] Spillover configurado (PTU primário, PAYGO overflow)
- [ ] Priority Processing limitado aos caminhos sensíveis à latência
- [ ] APIM load balancing entre backends PTU

### Observabilidade
- [ ] Métricas de consumo de tokens no Azure Monitor
- [ ] Dashboards de latência P50/P95/P99
- [ ] Tags de alocação de custo em todos os recursos Foundry
- [ ] Alertas em rates de 429 (indicador de throttling)
- [ ] Pipeline de avaliação de performance de modelo (drift detection)
- [ ] Token tracking do APIM habilitado (por app/time/usuário)
- [ ] Requests Priority separados por `ServiceTierRequest` e `ServiceTierResponse`

### Governança de custo
- [ ] Alertas de budget configurados
- [ ] Tags de chargeback para ambientes multi-time
- [ ] Monitoramento de utilização PTU (target: 70-85%)
- [ ] max_tokens ajustado por use case (com folga para raciocínio)
- [ ] Cadência de revisão regular (mensal) para otimização de tier

### Governança de modelo
- [ ] Monitoramento de lifecycle dos modelos (assinatura Azure Updates)
- [ ] Testes automatizados de qualidade por versão de modelo
- [ ] Plano de migração documentado (60+ dias antes da retirement)
- [ ] `versionUpgradeOption` definido de propósito em cada deployment Standard
- [ ] Runbook de migração PTU (não é automática)
- [ ] Semantic caching no APIM só onde a resposta não depende do usuário

## A progressão típica

A maioria dos times que eu acompanho segue este caminho:

![De POC a Produção](/img/foundry-progression.svg)

Não pule etapas. Cada fase ensina algo sobre seu workload que informa a próxima decisão.

## Por onde começar

1. Abra o [Playground do Foundry](https://ai.azure.com) e teste modelos contra seus use cases reais
2. Modele seus custos com [ptucalc.com](https://ptucalc.com) antes de comprometer com PTU
3. Se for usar PTU, ligue o spillover desde o dia 1. Não custa nada extra quando o PTU dá conta, mas salva quando picos acontecem
4. Configure monitoramento cedo. Não dá pra otimizar o que não se mede

---

## Próximos passos

1. **Deploy um modelo no Foundry.** Escolha o gpt-5.4-mini em PAYGO, conecte a um endpoint único, e rode um prompt de teste pela REST API. Tempo: 20 minutos.
2. **Rode o ptucalc com seu tráfego real.** Exporte o consumo de tokens do Azure Monitor e modele o ponto de break-even com a utilização média do mês, não com a do pico.
3. **Coloque APIM na frente.** Mesmo em dev. Configure uma policy com token-rate-limit e emit-token-metric. Isso te dá limite e observabilidade por aplicação desde o dia 1. Retry é outra policy.

---

**Links:**
- [Microsoft Foundry](https://ai.azure.com)
- [Documentação de Priority Processing](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/priority-processing)
- [PTU Calculator](https://ptucalc.com)
- [Documentação do Foundry](https://learn.microsoft.com/azure/foundry/)
- [Datas de aposentadoria dos modelos](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule)
- [Spillover em deployments provisionados](https://learn.microsoft.com/azure/foundry/openai/how-to/spillover-traffic-management)
- [Well-Architected Framework para IA](https://learn.microsoft.com/en-us/azure/well-architected/ai/)

---

*Dúvidas sobre estratégia de deploy ou otimização de custo? Deixa um comentário.*
