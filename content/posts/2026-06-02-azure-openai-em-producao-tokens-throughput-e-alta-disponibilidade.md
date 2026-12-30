---
slug: "azure-openai-em-producao-tokens-throughput-e-alta-disponibilidade"
translationKey: "azure-openai-in-production-tokens-throughput-and-high-availability"
aliases:
  - "/posts/azure-openai-em-producao-tokens-throughput-e-alta-disponibilidade/"
title: "Azure OpenAI em produção: tokens, throughput e alta disponibilidade"
description: "HTTP 429 não é bug, é capacity planning ruim. Deployment types, PTU vs Standard, multi-região, retry patterns e como não derrubar seu chatbot no launch day."
date: 2026-06-02T10:00:00-04:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - azure
  - azure-openai
  - ptu
  - rate-limiting
  - alta-disponibilidade
series:
  - "AI para Engenheiros de Infraestrutura"
---

Décimo primeiro post da série. No [anterior](/platform-ops-construindo-uma-plataforma-ai-self-service/), a gente montou a plataforma de IA self-service com multi-tenancy e scheduling. Agora vem o serviço que todo mundo quer usar: Azure OpenAI, e como rodar isso sem tomar 429 na cara.

**tl;dr:** Em produção, Azure OpenAI pede conta de TPM e RPM, retry com jitter e rota de escape entre deployments e regiões. Se você trata 429 como azar, o problema volta no próximo pico.

## O 429 que mudou tudo

Seu time lançou um chatbot interno na segunda-feira. No dia 1 foi só demo pra liderança e elogio no Slack. No dia 3 apareceu o primeiro "o bot tá lento". No dia 5, 30% dos requests já estavam voltando com HTTP 429. Você abre o Azure Monitor e dá de cara com o teto de 80K TPM.

A reação do time de data science costuma ser previsível: "aumenta o limite". Às vezes resolve. Muitas vezes não. Aumento de quota não sai na hora, e mais TPM não conserta prompt ruim, system prompt inchado ou retry mal escrito martelando o mesmo endpoint até throttling virar fila, timeout e confusão.

Antes de pedir mais capacidade, vale entender como o Azure OpenAI mede, limita e cobra esse serviço.

## Tokens: a unidade que manda

Token é um pedaço de palavra. LLM não processa texto caractere por caractere. Ele quebra o texto em subpalavras. Em inglês, 1 token costuma ficar perto de 4 caracteres ou 0,75 palavra. Em português a conta muda um pouco, mas a ordem de grandeza é parecida.

**Tudo no Azure OpenAI gira em torno de tokens:** cobrança, throughput, janela de contexto e rate limiting.

```
Total Tokens = System Prompt + User Input + Output (completion)
```

Num chatbot típico, você pode ter 500 tokens de system prompt, 300 de entrada e 800 de resposta. Isso dá 1.600 tokens por request. Multiplica isso por usuários concorrentes e requests por minuto. A necessidade real de throughput aparece daí.

Faça a conta com o teto do chatbot da segunda-feira: 80.000 TPM divididos por 1.600 tokens dão **50 requests por minuto**. É menos de um por segundo para a empresa inteira. Nenhum retry conserta isso.

Em modelo de raciocínio, some também os tokens que ele gasta pensando. Eles não aparecem na resposta, mas são cobrados e contados como saída.

**Tradução infra ↔ IA:** tokens são os pacotes desse mundo. TPM é seu teto de throughput por minuto. RPM é o limite de chamadas. O raciocínio operacional é o mesmo. Só mudam as unidades.

### Context windows

| Modelo | Janela total | Entrada máxima | Aposentadoria no Azure |
|--------|--------------|----------------|------------------------|
| `gpt-5.4` | 1,05M | 922K | 02/09/2027 |
| `gpt-5.4-mini` | 400K | 272K | 21/09/2027 |
| `gpt-5-mini` | 400K | 272K | 13/07/2027 |
| `gpt-4o` (2024-11-20) | 128K | 128K | 14/04/2027 |

*Consulta feita em dezembro de 2026. Modelo no Azure tem data para sair do ar, e deployment preso a uma versão aposentada passa a devolver erro. Coloque o [calendário de aposentadoria](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule) na mesma agenda dos seus certificados.*

Janela de contexto grande não é convite pra lotar tudo. Um request de 100K tokens consome o mesmo TPM que 62 requests de 1.600 tokens.

## Tipos de deployment: a decisão arquitetural

São duas escolhas independentes: como você paga (por token ou por capacidade provisionada) e onde o request é processado.

| Onde processa | Paga por token | Capacidade provisionada (PTU) |
|---------------|----------------|-------------------------------|
| Só na região do recurso | `Standard` | `ProvisionedManaged` |
| Dentro da zona de dados (EUA, UE ou APAC) | `DataZoneStandard` | `DataZoneProvisionedManaged` |
| Em qualquer região do Azure com o modelo | `GlobalStandard` | `GlobalProvisionedManaged` |

| Característica | Paga por token | PTU |
|---------------|----------------|-----|
| **Cobrança** | Por token de entrada e saída | Por PTU por hora, com ou sem tráfego. Reserva de 1 mês ou 1 ano dá desconto |
| **Throughput** | Limitado por quota (TPM/RPM) | Capacidade dedicada ao deployment |
| **Latência** | Variável, infra compartilhada | Mais previsível, com meta definida por modelo |
| **429** | Ao estourar a quota, ou quando a capacidade compartilhada aperta | Ao chegar a 100% de utilização |

Dois detalhes costumam passar batido:

- **Dado em repouso fica na geografia do recurso em todos os tipos.** O que muda é onde a inferência roda. Para o time de compliance, essa diferença decide o tipo de deployment.
- **Quota não é capacidade.** Ter quota de PTU aprovada não garante que exista capacidade na região. Crie o deployment primeiro e só depois compre a reserva, porque a reserva é desconto na fatura e não segura hardware.

### Quando usar cada um

1. **Carga variável, volume baixo, experimento?** Use Global Standard. É onde a quota padrão é maior e onde os modelos novos chegam primeiro.
2. **O processamento precisa ficar nos EUA ou na UE?** Use Data Zone Standard.
3. **Precisa ficar em uma única região?** Use Standard regional, e confira antes se o modelo existe lá. Muitos dos novos não existem.
4. **Volume alto e constante, com meta de latência?** Use PTU, no escopo que a residência de dados permitir.
5. **Produção crítica com rota de escape?** Use PTU como primário e um deployment por token como overflow.

### Criando deployments via CLI

```bash
# Criar o recurso Azure OpenAI
az cognitiveservices account create \
  --name aoai-prod \
  --resource-group rg-ai-prod \
  --kind OpenAI \
  --sku S0 \
  --location eastus \
  --custom-domain aoai-prod \
  --yes

# Criar um deployment pay-per-token
az cognitiveservices account deployment create \
  --name aoai-prod \
  --resource-group rg-ai-prod \
  --deployment-name chat-prod \
  --model-name gpt-5.4-mini \
  --model-version "2026-03-17" \
  --model-format OpenAI \
  --sku-name "GlobalStandard" \
  --sku-capacity 80
```

No pay-per-token, `sku-capacity` é o TPM em milhares. `80` significa 80K TPM.

O nome do deployment é `chat-prod`, e não o nome do modelo, de propósito. A aplicação chama o deployment. Quando o modelo for aposentado, você troca o que está atrás do nome sem mexer em código.

> **Throughput de PTU varia.** Cada modelo tem o seu TPM por PTU e o seu mínimo de PTUs, e o token de saída pesa mais que o de entrada. Use a [calculadora de capacidade do Foundry](https://ai.azure.com/nextgen/goto/build/models/ptu-calculator) com seu tráfego real e valide com load test antes de fechar arquitetura.

## Rate limiting: entendendo os dois eixos

No pay-per-token, o Azure OpenAI aplica dois limites independentes:

- **TPM** (Tokens Per Minute): total de tokens de entrada e saída processados por minuto
- **RPM** (Requests Per Minute): quantidade de chamadas por minuto, independentemente do tamanho

Você pode estourar TPM com poucos requests grandes, como RAG com documento longo, ou RPM com muitos requests pequenos, como classificação linha a linha. O tratamento é diferente em cada caso.

O RPM ainda tem uma pegadinha: ele é avaliado em janelas curtas, de 1 ou 10 segundos. Um deployment de 600 RPM aceita cerca de 10 requests por segundo. Um batch que dispara 50 de uma vez toma 429 com o gráfico por minuto quase vazio.

E nem todo 429 é quota. No pay-per-token a capacidade é compartilhada, e o serviço pode reduzir o seu limite efetivo por algumas horas quando a demanda aperta. Para saber qual é o caso, compare o header `x-ratelimit-limit-tokens` com o TPM que você configurou. Se o header vier menor, pedir mais quota não resolve. Detalhei esses casos em [Azure OpenAI 429 errors: why they happen and how to fix them](https://devblogs.microsoft.com/all-things-azure/azure-openai-429-errors-why-they-happen-and-how-to-fix-them/).

### Como checar o uso

```bash
az cognitiveservices usage list \
  --location eastus \
  --query "[?limit > \`0\`].{Quota:name.value, Usado:currentValue, Limite:limit}" \
  --output table
```

Esse comando mostra quanto da quota já foi **alocado** a deployments, por região, modelo e tipo. Ele não mostra consumo ao vivo. Consumo ao vivo você lê nos headers `x-ratelimit-remaining-tokens` e `x-ratelimit-remaining-requests`, que vêm em toda resposta.

## O padrão de retry correto (e o errado)

O erro mais comum é retry imediato em loop apertado. Isso pega um throttle pontual e transforma em tempestade.

O SDK `openai` já faz a parte certa sozinho: tenta de novo em 429, respeita o `Retry-After` e aplica jitter. O padrão são duas novas tentativas. Para a maioria das aplicações, subir esse número basta:

```python
client = OpenAI(base_url=..., api_key=..., max_retries=5)
```

Escreva o seu próprio loop só quando precisar de mais controle, como log por tentativa ou desvio para outro deployment. Nesse caso, desligue o retry do SDK:

```python
import random
import time

import openai
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

token_provider = get_bearer_token_provider(
    DefaultAzureCredential(), "https://ai.azure.com/.default"
)

client = OpenAI(
    base_url="https://aoai-prod.openai.azure.com/openai/v1/",
    api_key=token_provider,  # identidade do Entra ID, sem chave
    max_retries=0,           # desliga o retry embutido do SDK
)


def call_with_backoff(client, messages, max_retries=5, max_wait=60):
    for attempt in range(max_retries):
        try:
            return client.chat.completions.create(
                model="chat-prod",  # nome do deployment
                messages=messages,
            )
        except openai.RateLimitError as e:
            if attempt == max_retries - 1:
                raise
            headers = e.response.headers
            if "retry-after-ms" in headers:
                wait = float(headers["retry-after-ms"]) / 1000
            elif "retry-after" in headers:
                wait = float(headers["retry-after"])
            else:
                wait = 2 ** attempt
            if wait > max_wait:
                raise
            time.sleep(wait + random.uniform(0, 1))
```

Sem o `max_retries=0`, os dois retries se multiplicam. Cinco tentativas suas com duas novas tentativas do SDK em cada uma viram **15 chamadas**. Request que falha também conta no limite por minuto, então o throttling fica pior.

O `max_wait` também tem motivo. Em alguns casos o `Retry-After` vem com horas, e não segundos. Segurar a thread do usuário esse tempo todo é pior que devolver o erro ou mudar de rota.

**Respeite sempre `Retry-After` ou `retry-after-ms`** e coloque jitter aleatório. Sem isso, todos os clientes voltam ao mesmo tempo e você cria o próprio problema.

### Content filtering também consome capacidade

Filtro de conteúdo é uma coisa, rate limiting é outra, mas na operação eles aparecem no mesmo painel. Um prompt bloqueado pode retornar `400` com `content_filter`. Uma resposta gerada pode parar com `finish_reason=content_filter`. Em ambos os casos, houve trabalho até aquele ponto. Vale acompanhar chamadas filtradas junto com 429, e não como se fosse um detalhe sem relação com capacidade.

## Alta disponibilidade: múltiplos deployments

Em produção, não dependa de um deployment só, nem de uma região só.

### Arquitetura com APIM como gateway

Azure API Management na frente de vários deployments Azure OpenAI:

```
                       ┌──────────────────────────────┐
 app ──► APIM ──► pool │ prioridade 1: PTU (East US)  │
                       │ prioridade 2: Standard (W US)│
                       │ prioridade 3: Global Standard│
                       └──────────────────────────────┘
   circuito aberto na prioridade 1 → tráfego vai para a 2
```

1. **Primário:** deployment PTU em East US, com capacidade reservada
2. **Secundário:** deployment Standard em West US, pra overflow
3. **Terciário:** Global Standard, como rota final de contingência

Você não precisa mais escrever essa lógica toda em policy. O APIM tem **backend pool** com prioridade e **circuit breaker** que respeita o `Retry-After`:

```bicep
// apim, ptuUrl e paygoUrl vêm de parâmetros do template
var backends = [
  { name: 'aoai-ptu', url: ptuUrl }
  { name: 'aoai-paygo', url: paygoUrl }
]

resource backend 'Microsoft.ApiManagement/service/backends@2024-05-01' = [for b in backends: {
  parent: apim
  name: b.name
  properties: {
    url: b.url
    protocol: 'http'
    circuitBreaker: {
      rules: [
        {
          name: 'throttle-or-down'
          failureCondition: {
            count: 1
            interval: 'PT10S'
            statusCodeRanges: [
              { min: 429, max: 429 }
              { min: 500, max: 599 }
            ]
          }
          tripDuration: 'PT10S'
          acceptRetryAfter: true
        }
      ]
    }
  }
}]

resource pool 'Microsoft.ApiManagement/service/backends@2024-05-01' = {
  parent: apim
  name: 'aoai-pool'
  properties: {
    type: 'Pool'
    pool: {
      services: [
        { id: backend[0].id, priority: 1 }
        { id: backend[1].id, priority: 2 }
      ]
    }
  }
}
```

O grupo de prioridade 2 só recebe tráfego quando todos os backends da prioridade 1 estão com o circuito aberto. O circuit breaker sozinho protege os próximos requests, mas o que tomou o 429 ainda volta com erro. Para esse, some um retry curto na policy:

```xml
<inbound>
  <base />
  <set-backend-service backend-id="aoai-pool" />
</inbound>
<backend>
  <retry condition="@(context.Response.StatusCode == 429 || context.Response.StatusCode >= 500)"
         count="1" interval="1" first-fast-retry="true">
    <forward-request buffer-request-body="true" />
  </retry>
</backend>
```

Três cuidados antes de ligar isso:

- **Mesmo nome de deployment em todos os recursos.** O nome vai na chamada. Se cada região usar um nome diferente, o failover vira 404.
- **Residência de dados vale na contingência também.** Se o primário é regional por exigência legal, o Global Standard como última rota quebra essa exigência justo no dia do incidente. Use Data Zone ou outra região permitida.
- **O circuit breaker não existe no tier Consumption** e é aproximado, porque cada instância do gateway conta as falhas por conta própria.

Se o seu problema é só o pico em cima do PTU, veja antes o **spillover** nativo. Ele desvia o excedente do deployment provisionado para um deployment por token no mesmo recurso, sem gateway. Só não cobre queda de região.

### Monitoramento de capacidade

```bash
RES="/subscriptions/{sub}/resourceGroups/rg-ai-prod/providers/Microsoft.CognitiveServices/accounts/aoai-prod"

# Tokens processados por minuto
az monitor metrics list --resource "$RES" \
  --metrics "TokenTransaction" \
  --interval PT1M --aggregation Total \
  --filter "ModelDeploymentName eq 'chat-prod'"

# Requests por status code: aqui aparece a taxa de 429
az monitor metrics list --resource "$RES" \
  --metrics "AzureOpenAIRequests" \
  --interval PT1M --aggregation Total \
  --filter "ModelDeploymentName eq 'chat-prod' and StatusCode eq '*'"
```

Para PTU, a métrica que importa é `AzureOpenAIProvisionedManagedUtilizationV2`. Em 100%, o serviço começa a devolver 429.

### Alertas que importam

Os valores abaixo são ponto de partida. Ajuste com o seu tráfego.

| Métrica | Threshold | Ação |
|---------|-----------|------|
| TPM > 80% do alocado | Sustentado por 5 min | Reavaliar capacidade ou roteamento |
| Utilização de PTU > 90% | Sustentado por 5 min | Conferir spillover, avaliar mais PTUs |
| HTTP 429 rate > 1% | Sustentado por 2 min | Ativar overflow |
| TTFT P95 > 3s | Sustentado por 5 min | Investigar capacidade |
| Error rate > 5% | Imediato | Abrir incidente |

O Azure Monitor entrega mínimo, máximo e média para o tempo até o primeiro token (`AzureOpenAITimeToResponse`). P95 ele não calcula. Se a sua meta é percentil, meça na aplicação ou no gateway.

## Otimização de custo e performance

### Prompt caching

Prefixo repetido sai por preço menor, mas com duas condições: o prompt precisa ter pelo menos **1.024 tokens**, e os primeiros 1.024 precisam ser idênticos. Um caractere diferente ali zera o cache. Colocar data e hora no começo do system prompt é o jeito mais comum de perder o desconto sem perceber.

O chatbot do exemplo, com 500 tokens de system prompt, só aproveita cache quando o histórico da conversa passa desse mínimo. Coloque a parte fixa primeiro, a variável por último, e confira o campo `cached_tokens` no `usage` da resposta. A partir da família GPT-5.6, gravar no cache também pode ser cobrado.

### Roteamento entre modelos

Nem todo request precisa do modelo mais capaz, e mais caro.

| Tipo de request | Modelo | Justificativa |
|-----------------|--------|---------------|
| FAQ simples, classificação | `gpt-5.4-nano` ou `gpt-5.4-mini` | Custa uma fração do preço e costuma dar conta |
| Sumarização curta | `gpt-5.4-mini` | Qualidade suficiente pra texto simples |
| Raciocínio mais pesado | `gpt-5.4` | Vale pagar pelo modelo maior |
| Geração de código | `gpt-5.4` | Precisão costuma pesar mais que custo |

Um roteador simples, baseado em tamanho de input, intenção ou um classificador barato na frente, já costuma cortar uma parte bem relevante da conta. Antes de trocar o modelo de uma rota, [meça a qualidade com um conjunto de testes seu](/llm-evals-como-medir-se-seu-modelo-presta/).

## Leitura complementar

- [Azure OpenAI quotas and limits](https://learn.microsoft.com/azure/foundry/openai/quotas-limits)
- [Manage Azure OpenAI quota](https://learn.microsoft.com/azure/foundry/openai/how-to/quota)
- [Provisioned throughput](https://learn.microsoft.com/azure/foundry/openai/concepts/provisioned-throughput)
- [Backends, pools e circuit breaker no API Management](https://learn.microsoft.com/azure/api-management/backends)
- [Spillover para deployments provisionados](https://learn.microsoft.com/azure/foundry/openai/how-to/spillover-traffic-management)
- [Monitoring data reference for Azure OpenAI](https://learn.microsoft.com/azure/foundry/openai/monitor-openai-reference)

## No próximo post

Se você voltar ao chatbot da segunda-feira, a diferença agora é simples: ele aguenta o pico sem virar tempestade de 429. Azure OpenAI agora está com HA, retry decente e roteamento entre modelos sem gastar dinheiro por esporte. No próximo vem o **playbook de troubleshooting**: NVIDIA driver quebrado, CUDA OOM, pod preso em Pending e picos de latência que parecem mistério até você abrir os logs.

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que reúne a série inteira em ordem de leitura.*
