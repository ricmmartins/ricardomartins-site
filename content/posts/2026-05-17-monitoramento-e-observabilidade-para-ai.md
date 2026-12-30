---
slug: "monitoramento-e-observabilidade-para-ai"
translationKey: "monitoring-and-observability-for-ai"
aliases:
  - "/posts/monitoramento-e-observabilidade-para-ai/"
title: "Monitoramento e observabilidade para IA: quando o dashboard verde mente"
description: "Infra saudável não significa modelo funcionando. Model drift, GPU metrics, Azure OpenAI throttling e as 6 dimensões de observabilidade que você precisa cobrir."
date: 2026-05-17T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - azure
  - monitoramento
  - prometheus
  - grafana
  - opentelemetry
  - azure-openai
series:
  - "AI para Engenheiros de Infraestrutura"
---

Sétimo post da série. No [anterior](/mlops-ciclo-de-vida-do-modelo-pra-quem-e-de-infra/), colocamos modelos em produção com pipelines CI/CD. Agora: como saber se estão saudáveis?

**tl;dr:** Dashboard verde não basta. Você precisa observar GPU, custo, modelo, segurança, rede e dados ao mesmo tempo.

## A falha silenciosa

Seu endpoint Azure OpenAI retorna 200 OK em todo request. Latência normal, P95 abaixo de 800ms. CPU e memória dentro dos thresholds. Kubernetes mostra pods saudáveis, sem restarts. Por toda métrica de infra que você confia, o sistema está perfeito.

Mas os tickets de suporte não param. Usuários reportam que o chatbot "dá respostas piores". Respostas fluentes mas factualmente erradas. Alucinações aumentaram, sumarizações perdem pontos chave, sugestões de código introduzem bugs sutis.

Você puxa o monitoring stack. Azure Monitor: verde. Application Insights: verde. Grafana: tudo verde. Parede de métricas saudáveis enquanto o sistema está ativamente falhando seus usuários.

O problema é uma **regressão de qualidade**. Uma versão recém-ajustada por fine-tuning responde pior que a anterior, e as reclamações cresceram em duas semanas conforme ela recebia mais tráfego. Nenhum alerta disparou porque você monitora métricas de **infraestrutura**, não de **IA**. Seu stack de observabilidade foi construído pra workloads tradicionais onde "o servidor está up e respondendo" = "o sistema está funcionando". Em IA, um modelo pode estar rodando perfeitamente e mesmo assim estar **errado**.

Muita gente chama isso de *model drift*, mas a diferença muda a correção. Drift é quando o modelo continua igual e o mundo muda: produtos novos, vocabulário novo, perguntas diferentes. Pesos publicados não pioram sozinhos. Regressão vem de algo que você mudou, como a versão do modelo, o prompt, o índice de busca ou o filtro de conteúdo. Regressão se resolve com rollback. Drift pede dados novos, índice atualizado ou novo treino.

## As 6 dimensões de observabilidade de IA

Monitoramento tradicional cobre compute, rede e storage. Isso continua necessário, mas em IA não basta.

| # | Dimensão | O que monitorar | Prioridade |
|---|----------|----------------|-----------|
| 1 | **Compute (GPU)** | Utilização, memória, temperatura, ECC errors | P0 |
| 2 | **Custo** | GPU spend, tokens consumidos, custo por inference | P0 |
| 3 | **Modelo** | Accuracy, drift, latência, error rates | P1 |
| 4 | **Segurança** | Prompt injection, data exfiltration, consumo anômalo | P1 |
| 5 | **Rede** | InfiniBand health, cross-node latency, throughput | P2 |
| 6 | **Data** | Pipeline freshness, qualidade, falhas de ingestão | P2 |

**Tradução infra ↔ IA:** Monitorar um web server é acompanhar CPU, memória, disco e rede. Monitorar um workload de IA parece juntar web server, banco de dados, billing e QA no mesmo painel. O modelo consome recurso, mas também produz saída que pode estar certa ou errada. Infra tradicional quase nunca mede isso.

A dimensão 3 é a que teria pegado o caso da história, e ela precisa de um pipeline próprio. Mantenha um conjunto fixo de perguntas com respostas esperadas e rode a cada mudança de modelo, prompt ou índice, bloqueando o rollout se a nota cair. Em produção, avalie uma amostra pequena do tráfego real e compare a nota **por versão**, porque a média geral esconde um canary ruim enquanto ele tem só 10% do tráfego. Um avaliador automático (outro modelo fazendo papel de juiz) também erra, então confira parte das notas com revisão humana antes de acordar alguém por causa delas.

## GPU monitoring: o fundamento

### DCGM Exporter no AKS

Veja antes se o node pool já tem um exporter. Os [node pools com GPU gerenciada](https://learn.microsoft.com/azure/aks/aks-managed-gpu-nodes) do AKS vêm com o DCGM Exporter, e um segundo só adiciona carga e séries duplicadas.

Nos outros node pools, o NVIDIA DCGM Exporter roda como DaemonSet (um pod por nó GPU) e expõe métricas em formato Prometheus:

```bash
# Adicionar repo Helm da NVIDIA
helm repo add nvidia https://nvidia.github.io/dcgm-exporter/helm-charts
helm repo update

# Instalar DCGM Exporter como DaemonSet nos nós GPU
helm install dcgm-exporter nvidia/dcgm-exporter \
  --namespace gpu-monitoring \
  --create-namespace \
  --set nodeSelector.agentpool=gpu \
  --set serviceMonitor.enabled=false \
  --set 'tolerations[0].key=sku' \
  --set 'tolerations[0].operator=Equal' \
  --set 'tolerations[0].value=gpu' \
  --set 'tolerations[0].effect=NoSchedule'
```

Dois padrões do chart atrapalham aqui. O `ServiceMonitor` vem ligado e usa a CRD do Prometheus Operator, então a instalação falha num cluster que não tem essa CRD. As tolerations padrão também não cobrem taint de GPU: se o seu pool usa algo como `sku=gpu:NoSchedule`, o DaemonSet instala sem erro e roda zero pods. Ajuste a toleration pro seu taint.

### Azure Managed Prometheus

Elimina necessidade de rodar seu próprio Prometheus server:

```bash
# Habilitar Azure Monitor managed Prometheus
az aks update \
  --resource-group myResourceGroup \
  --name myAKSCluster \
  --enable-azure-monitor-metrics

# Verificar se está habilitado
az aks show \
  --resource-group myResourceGroup \
  --name myAKSCluster \
  --query "azureMonitorProfile.metrics.enabled"
```

Não conte com descoberta automática só porque o pod apareceu no cluster. Pra exporters próprios, como o DCGM, crie um `PodMonitor` ou `ServiceMonitor`. O grupo da API é o do Azure, [`azmonitoring.coreos.com/v1`](https://learn.microsoft.com/azure/azure-monitor/containers/prometheus-metrics-scrape-crd). O coletor gerenciado ignora objetos criados com o `monitoring.coreos.com` do projeto open source:

```yaml
apiVersion: azmonitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: dcgm-exporter
  namespace: gpu-monitoring
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: dcgm-exporter
  podMetricsEndpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

Confira se o seletor bate com os labels que o seu release do Helm usa.

### Métricas GPU e thresholds de alerta

Use esses números como ponto de partida, não como regra universal. Ajuste por SKU, workload, modelo, região e SLO, e valide com baseline do seu ambiente.

| Métrica | DCGM Name (4.9+) | Warning | Critical | Significa |
|---------|-----------|---------|----------|-----------|
| GPU Utilization | `DCGM_FI_DEV_GPU_UTIL_RATIO` | < 0,30 sustentado | < 0,10 sustentado | Possível desperdício de spend |
| GPU Memory Used | `DCGM_FI_DEV_FB_USED_BYTES` / (usada + livre) | > 85% | > 95% | Risco de OOM em treino |
| GPU Temperature | `DCGM_FI_DEV_GPU_TEMP_CELSIUS` | > 78°C | > 83°C | Perto de thermal throttling em muitos modelos |
| XID error | `DCGM_FI_DEV_XID_ERROR` | Qualquer código novo | 48, 79 | Erro de memória incorrigível, GPU fora do barramento |
| Row remapping | `DCGM_FI_DEV_ROW_REMAP_FAILED` | | > 0 | A memória não consegue mais se reparar: drene o nó e troque |

> **Atenção à versão:** o dcgm-exporter 4.9, de novembro de 2026, renomeou as [métricas padrão](https://github.com/NVIDIA/dcgm-exporter/blob/main/etc/default-counters.csv). Até a 4.8 elas são `DCGM_FI_DEV_GPU_UTIL` (de 0 a 100), `DCGM_FI_DEV_FB_USED` (em MiB), `DCGM_FI_DEV_GPU_TEMP` e `DCGM_FI_DEV_XID_ERRORS`. Ajuste o nome e o limite dos alertas, porque uma métrica que não existe mais não gera erro. O mesmo vale pra `DCGM_FI_DEV_ECC_DBE_VOL_TOTAL`, comum em alertas prontos: ela vem comentada na lista padrão, então o alerta nunca dispara se você não habilitar a métrica.

Como regras do Prometheus:

```yaml
groups:
  - name: gpu
    rules:
      # Exclua servidores que pré-alocam memória, como o vLLM
      - alert: GpuMemoryAlmostFull
        expr: |
          DCGM_FI_DEV_FB_USED_BYTES
            / (DCGM_FI_DEV_FB_USED_BYTES + DCGM_FI_DEV_FB_FREE_BYTES) > 0.95
        for: 10m
      # 48: erro de ECC incorrigível; 79: GPU caiu do barramento
      - alert: GpuFatalXid
        expr: DCGM_FI_DEV_XID_ERROR == 48 or DCGM_FI_DEV_XID_ERROR == 79
      # A GPU ficou sem linhas reservas ou falhou no remapeamento
      - alert: GpuRowRemapFailed
        expr: DCGM_FI_DEV_ROW_REMAP_FAILED > 0
      # Pega métrica renomeada ou coleta quebrada
      - alert: GpuMetricsMissing
        expr: absent(DCGM_FI_DEV_GPU_UTIL_RATIO)
        for: 10m
```

Dois desses alertas enganam fácil. Um servidor de inference como o vLLM reserva quase toda a memória da GPU ao subir, então uso acima de 90% é normal ali; acompanhe o uso do KV cache e a fila de requests. E a métrica de XID guarda o **último** código visto, então continua alta depois que o problema passou. Códigos como 13 e 31 muitas vezes vêm da aplicação, então não troque hardware só por causa deles.

> **Nuance:** GPU utilization mede a fração do tempo com pelo menos um kernel rodando, e não quanto do chip foi usado. Um job pequeno pode marcar 100%. E utilização baixa nem sempre é problema. Workloads de inference latency-sensitive intencionalmente mantêm utilização baixa pra manter respostas rápidas. Verifique se o workload otimiza pra throughput (training, alta utilização esperada) ou latência (inference, moderada OK).

## Monitoramento Azure OpenAI

### Métricas-chave

| Métrica | O que é | Quando investigar |
|---------|---------|-------------------|
| **TPM** (Tokens Per Minute) | Throughput contra capacity alocada | > 80% sustentado do limite |
| **RPM** (Requests Per Minute) | Calls individuais independente de tokens | Muitos requests pequenos saturando antes de TPM |
| **TTFT** (Time to First Token) | Latência percebida pra streaming | > 2 segundos (sente lento pro usuário) |
| **HTTP 429 Rate** | Sinal de throttling | > 1% sustentado |

No Azure Monitor, esses sinais têm [nomes específicos](https://learn.microsoft.com/azure/foundry/openai/monitor-openai-reference): `ProcessedPromptTokens` e `GeneratedTokens` pra tokens, `AzureOpenAIRequests` separada por `StatusCode` pra 429, `AzureOpenAITimeToResponse` pro tempo até o primeiro token em streaming e `AzureOpenAIProvisionedManagedUtilizationV2` se você usa throughput provisionado. As métricas de latência podem não aparecer em deployments Standard, então meça o TTFT no cliente também. É o único número que inclui a sua rede e o seu gateway.

```bash
az monitor metrics list \
  --resource "/subscriptions/<sub-id>/resourceGroups/myRG/providers/Microsoft.CognitiveServices/accounts/myAOAI" \
  --metrics AzureOpenAIRequests \
  --filter "StatusCode eq '429'" \
  --interval PT1M \
  --aggregation Total
```

Algum 429 é esperado quando o cliente faz retry com backoff e respeita o `retry-after`. O que importa é quantos requests falham depois da última tentativa.

**Tradução infra ↔ IA:** TPM limits são como bandwidth throttling. RPM limits são como connection-rate limiting. Token budgets são o equivalente em IA das quotas de transferência.

### Habilitar diagnostic logging

```bash
az monitor diagnostic-settings create \
  --resource "/subscriptions/<sub-id>/resourceGroups/myRG/providers/Microsoft.CognitiveServices/accounts/myAOAI" \
  --name "aoai-diagnostics" \
  --workspace "/subscriptions/<sub-id>/resourceGroups/myRG/providers/Microsoft.OperationalInsights/workspaces/myWorkspace" \
  --logs '[{"category":"RequestResponse","enabled":true},{"category":"AzureOpenAIRequestUsage","enabled":true},{"category":"Audit","enabled":true}]' \
  --metrics '[{"category":"AllMetrics","enabled":true}]'
```

> **Cuidado com volume:** Um deployment processando 1.000 RPM gera ~1,44 milhão de log entries por dia. Configure retention no Log Analytics: 30 dias pra debugging operacional e mais tempo só quando houver requisito de compliance.

## Observabilidade na aplicação

### OpenTelemetry pra distributed tracing

O `configure_azure_monitor()` lê a connection string da variável de ambiente `APPLICATIONINSIGHTS_CONNECTION_STRING` e falha sem ela. Os atributos de token seguem as [convenções do OpenTelemetry pra IA generativa](https://github.com/open-telemetry/semantic-conventions-genai), então ferramentas que conhecem o padrão conseguem ler seus traces.

Aplicações de IA modernas envolvem vários serviços: API gateway, preprocessing, embedding, vector search, LLM inference, post-processing. OpenTelemetry acompanha um request pelo pipeline inteiro:

```python
from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import trace

configure_azure_monitor()
tracer = trace.get_tracer("inference-pipeline")

def process_request(user_query):
    with tracer.start_as_current_span("inference-pipeline") as span:
        with tracer.start_as_current_span("generate-embedding"):
            embedding = embed(user_query)

        with tracer.start_as_current_span("vector-search"):
            context = search(embedding, top_k=5)

        with tracer.start_as_current_span("llm-inference") as llm_span:
            response = generate(user_query, context)
            llm_span.set_attribute("gen_ai.usage.input_tokens", response.usage.prompt_tokens)
            llm_span.set_attribute("gen_ai.usage.output_tokens", response.usage.completion_tokens)

        return response
```

### Métricas custom pra IA

- **Inference latency percentiles** (P50, P95, P99): P50 = experiência típica, P95/P99 = tail latency
- **Tokens per second**: throughput de LLM inference. Caindo com a mesma carga = prompts mais longos, memory pressure ou throttling da GPU
- **Queue depth**: requests esperando GPU. Crescendo com throughput estável = precisa scale out
- **Cache hit rate**: pra semantic caching. Hit rate alto = menos latência e custo

### Structured logging (obrigatório)

```python
import json
import logging
from datetime import datetime, timezone

class StructuredFormatter(logging.Formatter):
    def format(self, record):
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "service": getattr(record, "service", "inference-api"),
            "model_version": getattr(record, "model_version", "unknown"),
            "request_id": getattr(record, "request_id", None),
            "tokens_used": getattr(record, "tokens_used", None),
            "latency_ms": getattr(record, "latency_ms", None),
        }
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry)
```

```python
handler = logging.StreamHandler()
handler.setFormatter(StructuredFormatter())
logger = logging.getLogger("inference")
logger.addHandler(handler)
logger.setLevel(logging.INFO)

logger.info("completion ok", extra={"model_version": "3", "request_id": "abc", "tokens_used": 812, "latency_ms": 640})
```

Deixe prompts e respostas fora desse log por padrão. Eles podem carregar dado pessoal, e log costuma ter acesso mais aberto e retenção mais longa do que o banco da aplicação.

Sempre logue model version e deployment name junto com trace e métrica. Quando você fizer deploy de uma versão nova e a latência subir 40%, precisa ligar os pontos rápido.

## No próximo post

Com monitoring cobrindo as 6 dimensões, você consegue explicar por que o dashboard estava verde enquanto o chatbot piorava. No próximo post, vamos falar de **segurança pra IA**: prompt injection, data leakage, managed identities, private endpoints e as ameaças que seu WAF não vai pegar.

## Leitura complementar
- [Azure Monitor](https://learn.microsoft.com/azure/azure-monitor/)
- [Azure Monitor OpenTelemetry](https://learn.microsoft.com/azure/azure-monitor/app/opentelemetry-enable)
- [Azure AI services diagnostic logging](https://learn.microsoft.com/azure/ai-services/diagnostic-logging)

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que reúne a série inteira em ordem de leitura.*
