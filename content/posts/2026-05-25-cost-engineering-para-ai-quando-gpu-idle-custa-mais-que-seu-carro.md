---
slug: "cost-engineering-para-ai-quando-gpu-idle-custa-mais-que-seu-carro"
translationKey: "cost-engineering-for-ai-when-idle-gpus-cost-more-than-your-car"
aliases:
  - "/posts/cost-engineering-para-ai-quando-gpu-idle-custa-mais-que-seu-carro/"
title: "Cost engineering para IA: quando GPU idle custa mais que seu carro"
description: "GPU idle num fim de semana custa R$25.000. Spot VMs, PTU vs pay-per-token, right-sizing, tagging e FinOps pra manter o CFO feliz sem frear inovação."
date: 2026-05-25T10:00:00-04:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - azure
  - finops
  - custos
  - spot-vms
  - reserved-instances
  - azure-openai
series:
  - "AI para Engenheiros de Infraestrutura"
---

Nono post da série. No [anterior](/seguranca-para-ai-ameacas-que-seu-firewall-nao-pega/), blindamos a plataforma contra prompt injection e data leakage. Agora: como não falir no processo.

**tl;dr:** GPU cara sem controle vira incidente financeiro. Resolva com auto-shutdown, right-sizing, Spot, budgets e escolha certa entre Standard e PTU.

## A segunda-feira de R$650.000

Segunda de manhã. Café na mão, e-mail do financeiro no subject line: "URGENTE: fatura Azure $127.000, explicar." Forecast era $42.000. Dois VMs ND96isr_H100_v5, provisionados três semanas atrás pra um "experimento rápido", nunca desligados. A ~$98/hora cada, rodando 24/7 por três semanas: uns $99.000 em GPU parada. Ninguém usando. Ninguém lembrava que existiam.

Não é hipotético. Variações dessa história acontecem todo mês em organizações ao redor do mundo. O ML engineer que provisionou não era negligente. Ele estava iterando rápido, que é exatamente o que você quer. A falha foi sistêmica: faltavam políticas de auto-shutdown, alertas de budget e tags ligando os VMs a um projeto ou dono.

## Por que cost engineering pra IA é diferente

| Fator | Infra tradicional | Workloads de IA |
|-------|-------------------|--------------|
| **Custo por VM** | ~$0.19/hora (D4s_v5) | ~$98/hora (ND96isr_H100_v5) |
| **VM idle no fim de semana** | ~$9 | ~$4.700 |
| **Padrão de uso** | Steady-state | Bursty (0 → 64 GPUs → 0) |
| **Pricing model** | Por hora/segundo | Por hora + por token |
| **Margem de erro** | Centenas de dólares | Dezenas de milhares |

**Tradução infra ↔ IA:** GPU idle é como deixar todas as luzes de um estádio ligadas depois do jogo. A conta de energia é enorme, ninguém se beneficia, e o fix é um timer simples. Mas alguém precisa instalar o timer antes do primeiro jogo.

## Fórmulas de custo

### Training (GPU VMs)

```
Training Cost = (Número de VMs × Horas × Preço/VM-hora) + Storage + Networking
```

**Exemplo: fine-tuning de modelo 7B**

| Componente | Cálculo | Custo |
|-----------|---------|-------|
| Compute | 2× `NC24ads_A100_v4` (1 A100 cada) × 18h × $3.67/h | $132 |
| Storage | 500 GB Premium SSD × 18h | ~$2.50 |
| Networking | Negligível (single VM) | ~$0 |
| **Total** | | **~$135** |

**Exemplo: fine-tuning completo de modelo 70B em 64 GPUs H100**

| Componente | Cálculo | Custo |
|-----------|---------|-------|
| Compute | 8× `ND96isr_H100_v5` × 72h × $98.32/h | ~$56.632 |
| Storage | 10 TB × 72h | ~$85 |
| **Total** | | **~$56.717** |

Isso é fine-tuning, não pre-training. São 4.608 horas de GPU. O pre-training do Llama 3 70B consumiu [6,4 milhões de horas de H100](https://huggingface.co/meta-llama/Meta-Llama-3-70B), o que daria uns $78 milhões a preço de tabela no Azure. Se alguém pedir orçamento para "treinar um 70B", descubra primeiro qual dos dois a pessoa quer.

A conta mostra por que right-sizing não é detalhe. Por GPU, H100 custa $12,29 por hora na ND96isr e A100 custa $3,67 na NC24ads. São 3,3 vezes mais. Só compensa se o job terminar mais de 3,3 vezes mais rápido.

### Inference (Azure OpenAI, pay-per-token)

Preços mudam por modelo, região e tipo de contrato. Para referência atualizada: [Azure OpenAI pricing](https://azure.microsoft.com/pricing/details/azure-openai/) e [Virtual Machines pricing](https://azure.microsoft.com/pricing/details/virtual-machines/linux/).

```
Inference Cost = Requests × (Input Tokens × Preço Input + Output Tokens × Preço Output) / 1M
```

Os exemplos usam preço Global Standard de dezembro de 2026.

**Exemplo: chatbot com gpt-5.4 (10K requests/dia)**

| Componente | Cálculo | Custo |
|-----------|---------|-------|
| Input tokens | 10.000 req × 800 tokens × $2.50/1M | $20/dia |
| Output tokens | 10.000 req × 400 tokens × $15/1M | $60/dia |
| **Mensal** | $80/dia × 30 | **~$2.400/mês** |

**Mesmo chatbot com gpt-5.4-mini:**

| Componente | Cálculo | Custo |
|-----------|---------|-------|
| Input tokens | 10.000 req × 800 tokens × $0.75/1M | $6/dia |
| Output tokens | 10.000 req × 400 tokens × $4.50/1M | $18/dia |
| **Mensal** | $24/dia × 30 | **~$720/mês** |

Redução de 70%. O output é um terço dos tokens e três quartos da conta. Em modelo de raciocínio, os tokens de raciocínio também são cobrados como output, mesmo sem aparecer na resposta. Meça o `usage` real antes de fechar a estimativa.

Pra muitos cenários de suporte ao cliente o mini basta. Teste com suas perguntas reais antes de trocar.

## Modelos de compra

| Fator | Pay-as-you-go | Reserved 1 ano | Reserved 3 anos | Spot VMs |
|-------|--------------|----------------|-----------------|----------|
| **Desconto** | 0% (baseline) | ~30-40% | ~50-60% | ~60-90% |
| **Compromisso** | Nenhum | 1 ano | 3 anos | Nenhum |
| **Risco de eviction** | Nenhum | Nenhum | Nenhum | Alto |
| **Melhor pra** | Experimentação | Inference estável | Training clusters long-term | Training fault-tolerant |
| **Previsibilidade** | Baixa | Alta | Alta | Baixa |

Esses descontos são faixas. Nem toda GPU tem todas as opções, então confira o SKU antes de montar o business case. Uma reserva de 1 ano de `ND96isr_H100_v5` em East US sai por $551.221, uns 36% abaixo do pay-as-you-go, e só vale a pena se a VM ficar ligada mais de 64% das horas do ano. Expliquei a mecânica em [Azure Reservations e Savings Plans](/desvendando-azure-reservations-e-savings-plans/).

> **Não reserve antes de ter dados.** Espere 2-3 meses de utilização real antes de commitar reserved instances. Muitas organizações reservam cedo demais e acabam pagando por GPUs que não usam.

## Spot VMs: 60-90% de desconto com um porém

Azure Spot VMs oferecem o mesmo hardware GPU com desconto grande, mas Azure pode retomar a VM com 30 segundos de aviso. Funciona quando seu framework suporta **checkpoint-and-resume**.

### Quando Spot é seguro

- Framework salva estado periodicamente (weights, optimizer state, epoch atual)
- Checkpoints vão pra storage durável (Blob Storage, não disco local)
- Exemplos: PyTorch Lightning (`ModelCheckpoint`), DeepSpeed (checkpointing automático), Hugging Face Transformers (`save_steps` + `resume_from_checkpoint`)

### Quando Spot não é seguro

- Deadline inegociável (evictions repetidas podem atrasar)
- Checkpointing não implementado (cada eviction reinicia do zero, pode custar mais que pay-as-you-go)
- Jobs muito curtos (< 1 hora; overhead de checkpoint/resume não compensa)
- Inference em produção (precisa de garantias de disponibilidade)

### Economia real

Preços de East US em dezembro de 2026, com Spot 81% abaixo do pay-as-you-go nos dois SKUs:

| Cenário | Pay-as-you-go | Spot | Economia |
|---------|--------------|------------------|----------|
| 8× `NC24ads_A100_v4` (8 GPUs), 72 horas | $2.116 | $391 | $1.725 |
| 1× `ND96isr_H100_v5` (8 GPUs), 72 horas | $7.079 | $1.308 | $5.771 |

O preço Spot muda com a região e com a demanda. Some a isso o tempo refeito depois de cada eviction.

> **Checkpoint frequency:** Se training custa $50/hora, checkpoint a cada 15 minutos limita re-work a $12.50 por eviction. E o checkpoint precisa ir pra Blob Storage, não disco local (que é perdido na eviction).

## Right-sizing: não use H100 quando T4 resolve

Comece pela memória. Só os pesos ocupam parâmetros × bytes por parâmetro: um 13B em FP16 são 26 GB, um 70B são 140 GB. Em INT4, cerca de 6,5 GB e 35 GB. KV cache e overhead entram por cima.

| Workload | SKU inicial | Por quê |
|----------|----------------|---------|
| Inference até 13B em INT4 | NC-series T4 (16 GB) | Os pesos cabem e sobra espaço pro KV cache. Em FP16, 13B não cabe |
| Inference 13B FP16, ou 70B em INT4 | NC-series A100 (80 GB) | 70B em FP16 não cabe numa GPU só, precisa de pelo menos duas |
| Fine-tuning até 13B | NC-series A100 (1-2 GPUs) | Suficiente com LoRA/QLoRA |
| Fine-tuning 70B com LoRA/QLoRA | ND-series A100 (8 GPUs) | Multi-GPU com NVLink. Fine-tuning completo pede vários nós |
| Pre-training | ND-series H100 | NVLink dentro do nó e InfiniBand entre nós |

### Auto-shutdown pra dev/test (obrigatório)

```bash
# Configurar auto-shutdown às 19:00 UTC (ajuste pro seu fuso)
az vm auto-shutdown \
  --resource-group rg-ai-dev \
  --name gpu-vm-experiment-01 \
  --time 1900
```

Um ND96isr_H100_v5 parado durante um fim de semana de 48 horas: ~$4.700. Auto-shutdown corta quase tudo.

Ele vale para VM avulsa e desaloca a máquina, que é o que para a cobrança de compute. Desligar de dentro do sistema operacional não desaloca. Em AKS, o equivalente é o autoscaler com node pool de GPU em `min-count 0`.

## Azure OpenAI: Standard vs PTU

| Fator | Standard (pay-per-token) | Provisioned Throughput (PTU) |
|-------|--------------------------|------------------------------|
| **Pricing** | Por token consumido | Por PTU-hora, usando ou não |
| **Compromisso** | Nenhum | Nenhum. Reserva de 1 mês ou 1 ano é opcional e dá desconto |
| **Melhor pra** | Tráfego variável/imprevisível | Tráfego alto e constante |
| **Latência** | Compartilhada (variável) | Dedicada (consistente) |
| **Custo alto volume** | Escala linear | Fixo, depende da utilização média |
| **Scale to zero** | Sim | Não (mínimo PTU) |

**Faça a conta, não use regra de bolso.** Um PTU de gpt-5.4-mini entrega 7.900 tokens de input por minuto, e cada token de output conta como 6. Rodando a 100% o mês inteiro, isso equivale a uns $260 no Standard. O mesmo PTU Global custa:

| Como você paga o PTU Global | Custo por PTU/mês | Utilização média para empatar |
|---|---|---|
| Por hora ($1/h) | $730 | Não empata |
| Reserva de 1 mês | $260 | ~100% |
| Reserva de 1 ano | $221 | ~85% |

A média é de 24 horas por dia, sete dias por semana. Tráfego de horário comercial raramente chega lá. Prompt caching ajuda o PTU, porque no gpt-5.4-mini token em cache não consome capacidade, e no Standard ainda paga 10% do preço. A preço de tabela, o motivo principal para comprar PTU é latência consistente e capacidade reservada. A economia vem depois, se a utilização for alta mesmo.

### Otimizações de tokens

- **Prompt caching:** Azure OpenAI suporta cache automático pra prefixos repetidos. System prompt estático no início = tokens cached a preço reduzido
- **System prompts mais curtos:** Um prompt de 3.000 tokens que poderia ser 800 desperdiça 2.200 tokens por request. A 10.000 req/dia com gpt-5.4 = ~$55/dia em tokens desnecessários, ou ~$5,50 se todos vierem do cache
- **`max_tokens`:** Se a app precisa de respostas de 200 palavras, não permita 2.000 tokens. Em modelo de raciocínio o parâmetro é `max_completion_tokens` e o limite inclui o raciocínio, então deixe folga ou a resposta volta vazia
- **Multi-model routing:** Queries simples (classificação, extração, FAQ) pro gpt-5.4-mini, complexas pro gpt-5.4. Se 70% do tráfego puder ir pro mini, a conta cai uns 49%

## FinOps: tagging obrigatório

Todo recurso de IA precisa no mínimo:

| Tag | Propósito | Exemplo |
|-----|-----------|---------|
| `project` | Atribuição de custo | `project:chatbot-v2` |
| `team` | Responsável | `team:ml-engineering` |
| `environment` | Lifecycle | `environment:dev` |
| `owner` | Pessoa accountable | `owner:joao.silva` |
| `expected-end-date` | Quando descomissionar | `expected-end-date:2026-06-15` |

```bash
# Encontrar VMs GPU sem a tag owner
az vm list \
  --query "[?starts_with(hardwareProfile.vmSize, 'Standard_N') && tags.owner == null].[name, resourceGroup, hardwareProfile.vmSize]" \
  --output table
```

Esse comando só enxerga VM avulsa. Nós de AKS são instâncias de scale set, então confira também os node pools com `az aks nodepool list`.

### Budget alerts (configure antes de provisionar)

O `az consumption budget create` cria o budget, mas não tem parâmetro para os alertas. Em Bicep dá pra versionar os dois juntos:

```bicep
param contactEmails array = [
  'finops@contoso.com'
]

resource budget 'Microsoft.Consumption/budgets@2023-11-01' = {
  name: 'ai-gpu-monthly'
  properties: {
    category: 'Cost'
    amount: 50000
    timeGrain: 'Monthly'
    timePeriod: {
      startDate: '2027-01-01'
      endDate: '2027-12-31'
    }
    notifications: {
      actual80: {
        enabled: true
        operator: 'GreaterThan'
        threshold: 80
        thresholdType: 'Actual'
        contactEmails: contactEmails
      }
      forecast100: {
        enabled: true
        operator: 'GreaterThan'
        threshold: 100
        thresholdType: 'Forecasted'
        contactEmails: contactEmails
      }
    }
  }
}
```

```bash
az deployment group create \
  --resource-group rg-ai-prod \
  --template-file budget.bicep
```

O segundo alerta usa `Forecasted`, então avisa quando a projeção do mês passa do limite, antes do gasto acontecer. Budget só avisa. Ele não desliga nada, e os dados de custo chegam com horas de atraso. Quem impede o gasto é quota, policy e auto-shutdown.

## No próximo post

Dinheiro sob controle. E se você não quiser outro e-mail de "URGENTE: fatura Azure", o próximo passo é tirar provisioning manual do caminho. No próximo, vamos falar de **platform ops**: como sair do modo "provisionador de GPU sob demanda" e construir uma plataforma de IA self-service com multi-tenancy, quotas, filas de GPU e governança.

## Leitura complementar
- [Azure Cost Management + Billing](https://learn.microsoft.com/azure/cost-management-billing/)
- [Azure pricing - Virtual Machines](https://azure.microsoft.com/pricing/details/virtual-machines/linux/)
- [Azure pricing - Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/)

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que reúne a série inteira em ordem de leitura.*
