---
slug: "troubleshooting-playbook-os-incidentes-que-vao-te-acordar-as-2am"
translationKey: "troubleshooting-playbook-incidents-that-will-wake-you-at-2am"
aliases:
  - "/posts/troubleshooting-playbook-os-incidentes-que-vao-te-acordar-as-2am/"
title: "Troubleshooting playbook: os incidentes que vão te acordar às 2AM"
description: "NVIDIA driver crash, CUDA OOM, pods stuck em Pending, 429 storm e latency spikes. Sintomas, diagnóstico, root cause e prevenção pra cada cenário real."
date: 2026-06-06T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - azure
  - troubleshooting
  - nvidia
  - kubernetes
  - gpu
  - azure-openai
series:
  - "AI para Engenheiros de Infraestrutura"
---

Décimo segundo post da série. No [anterior](/azure-openai-em-producao-tokens-throughput-e-alta-disponibilidade/), operamos Azure OpenAI com HA e retry decente. Agora vem a parte menos charmosa: quando o diagrama bonito encosta na vida real.

Este post está organizado em cenários reais de falha. Cada um segue: **Sintomas → Diagnóstico → Root cause → Resolução → Prevenção**. Leia uma vez pra formar repertório. Depois deixa salvo. Você ainda vai voltar aqui.

**tl;dr:** Este playbook cobre cinco falhas comuns em workloads de IA: driver, CUDA OOM, pod Pending, 429 e latência. A meta é reduzir o tempo entre sintoma, hipótese e ação segura.

## Cenário 1: NVIDIA driver crash após kernel update

### Sintomas

Segunda de manhã. O time de ML avisa que todos os workloads com GPU falharam no fim de semana. Ninguém fez deploy. Você entra por SSH:

```bash
$ nvidia-smi
NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.
Make sure that the latest NVIDIA driver is installed and running.
```

Container com GPU não sobe. Job de treino morreu. A VM parece saudável, e carga de CPU continua rodando normalmente.

### Diagnóstico

```bash
# Verificar se o módulo do driver existe para o kernel atual
modinfo nvidia
# modinfo: ERROR: Module nvidia not found.

# Kernel atual
uname -r
# 6.8.0-1078-azure

# Para quais kernels o DKMS compilou o módulo
dkms status | grep nvidia
# nvidia/580.196.11, 6.8.0-1077-azure, x86_64: installed

# O que aconteceu
grep -A 5 "linux-image" /var/log/apt/history.log
# unattended-upgrade instalou um kernel novo

# Se o DKMS tentou compilar e o que ele respondeu
grep -A 3 "dkms: running" /var/log/unattended-upgrades/unattended-upgrades-dpkg.log
# * dkms: running auto installation service for kernel 6.8.0-1078-azure
# Error! Your kernel headers for kernel 6.8.0-1078-azure cannot be found.
```

Leia o `dkms status` procurando o kernel do `uname -r`. Aqui só aparece o 1077, e a VM está no 1078. O `installed` engana, porque vale para o kernel daquela linha. Para o kernel novo o DKMS não mostra erro nem linha pendente, a linha simplesmente falta.

Se aparecer só `nvidia/580.196.11: added`, sem kernel nenhum, o código-fonte está registrado e o módulo não foi compilado para nenhum kernel. Aí o problema vem de antes desta atualização.

### Root cause

O `unattended-upgrades` do Ubuntu instalou um kernel novo sozinho. O módulo do driver NVIDIA precisa existir para a versão do kernel que está em execução. O DKMS tenta recompilar quando o kernel novo é instalado, mas precisa dos headers daquela versão. Sem eles, ele escreve o erro no log e a instalação do kernel termina com sucesso mesmo assim. Nada parece errado até o reboot, quando a VM volta com o kernel novo e sem um módulo NVIDIA compatível.

### Resolução

Primeiro tente recompilar o módulo para o kernel que está rodando. Em geral o que faltou foi o pacote de headers:

```bash
sudo apt-get update
sudo apt-get install -y linux-headers-$(uname -r)
sudo dkms autoinstall
dkms status | grep "$(uname -r)"
sudo modprobe nvidia
nvidia-smi
```

Com o DKMS do Ubuntu, instalar os headers já dispara a compilação. O `dkms autoinstall` fica como garantia e não faz nada se o módulo já estiver pronto. Não confie no código de saída dele: no DKMS 2.8.7, do Ubuntu 22.04, ele devolve 0 mesmo quando faltam os headers. O que confirma é a linha com o kernel atual no `dkms status`.

Para não repetir na próxima atualização, instale também o metapacote `linux-headers-azure`, que acompanha o kernel do `linux-image-azure`. Se a sua imagem usa outra variante do kernel, use o metapacote de headers dela.

Se precisar da GPU agora e a compilação falhar, volte pelo GRUB para o kernel anterior, que ainda tem o módulo, e investigue com calma.

Se o driver foi instalado pela extensão do Azure, remova e instale de novo. Rodar o `set` por cima de uma extensão que já está lá pode não refazer nada:

```bash
az vm extension delete \
  --resource-group myRG \
  --vm-name myGPUVM \
  --name NvidiaGpuDriverLinux

az vm extension set \
  --resource-group myRG \
  --vm-name myGPUVM \
  --name NvidiaGpuDriverLinux \
  --publisher Microsoft.HpcCompute
```

Se o módulo existe e mesmo assim não carrega, olhe o Secure Boot com `mokutil --sb-state`. A extensão não suporta Secure Boot.

### Prevenção

Desabilite upgrade automático de kernel nas VMs com GPU. Adicione isto em `/etc/apt/apt.conf.d/50unattended-upgrades`:

```
Unattended-Upgrade::Package-Blacklist {
    "linux-azure";
    "linux-image";
    "linux-headers";
    "linux-modules";
};
```

Isso também segura correção de segurança do kernel. Então marque a janela: atualize numa VM de teste, confira o `nvidia-smi` depois do reboot e só aí leve para as outras. Não use `apt-mark hold` no kernel que acabou de quebrar, porque você prende a máquina justamente na versão com problema.

A extensão instala o driver, mas não atualiza depois. Isso continua com você.

Em AKS a história muda. O driver vem com a imagem do nó, e o caminho é atualizar o node pool, não mexer no nó por SSH.

> **Essa falha é silenciosa.** A VM sobe, responde a SSH e passa health check. Só a parte de GPU morre. Se você não monitora `nvidia-smi`, descobre quando alguém começa a reclamar.

## Cenário 2: CUDA Out of Memory durante fine-tuning

### Sintomas

O job de fine-tuning começa bem, roda de 10 a 30 minutos e cai:

```
RuntimeError: CUDA out of memory. Tried to allocate 2.00 GiB
(GPU 0; 79.15 GiB total capacity; 77.42 GiB already allocated;
1.08 GiB free; 78.02 GiB reserved in total by PyTorch)
```

"Mas funcionou nos primeiros 500 steps."

### Diagnóstico

```bash
# Monitoramento contínuo de memória da GPU
watch -n 1 nvidia-smi

# Log de memória para análise
nvidia-smi --query-gpu=timestamp,memory.used,memory.free,utilization.gpu \
  --format=csv -l 5 > gpu_memory.csv
```

Calcule a memória esperada para um modelo 7B com AdamW. O número depende de como os pesos ficam na memória:

| Componente | Tudo em BF16 | Pesos em FP32 (`bf16=True` com modelo carregado em FP32) |
|-----------|---------|---------|
| Parâmetros | ~14 GB | ~28 GB |
| Gradientes | ~14 GB | ~28 GB |
| Estados do otimizador (2 por parâmetro) | ~28 GB | ~56 GB |
| **Subtotal** | **~56 GB** | **~112 GB** |
| Ativações | Crescem com batch × tamanho da sequência | Idem |

Na segunda coluna o job cairia no primeiro `optimizer.step()` numa GPU de 80 GB. O nosso passou de 500 steps, então estávamos na primeira: 56 GB fixos e uns 23 GB de folga para ativações.

### Root cause

O batch size estava em 8. No começo do treino, as sequências curtas do dataset geravam ativações menores. Quando o data loader chegou nas sequências longas, a memória de ativação cresceu até bater no limite. O OOM não apareceu no step 1 porque os primeiros batches cabiam.

### Resolução

```python
from peft import LoraConfig, get_peft_model
from transformers import TrainingArguments

# Correção imediata: reduzir batch size e manter batch efetivo com acumulação
training_args = TrainingArguments(
    output_dir="./out",
    bf16=True,
    per_device_train_batch_size=2,
    gradient_accumulation_steps=4,
)

# Correção melhor: gradient checkpointing troca mais compute por menos memória
model.config.use_cache = False
model.gradient_checkpointing_enable()

# Para modelos maiores: LoRA treina uma fração pequena dos parâmetros
lora_config = LoraConfig(
    r=16,
    lora_alpha=32,
    target_modules=["q_proj", "v_proj"],
    lora_dropout=0.05,
    task_type="CAUSAL_LM",
)
model.enable_input_require_grads()  # necessário com gradient checkpointing
model = get_peft_model(model, lora_config)
model.print_trainable_parameters()
# trainable params: 8.4M || all params: 6.75B || trainable%: 0.124%
```

### Prevenção

- Calcule a memória antes de começar
- Defina o tamanho máximo de sequência explicitamente pra segurar as ativações (`max_length` no TRL atual, `max_seq_length` em versões antigas)
- Antes do job longo, rode alguns steps só com as sequências maiores do dataset. Se for estourar, estoura em dois minutos
- Use `gradient_accumulation_steps` pra manter batch efetivo alto com batch por GPU menor

> Se o OOM aparece em steps aleatórios, e não sempre no mesmo step, desconfie de sequência com tamanho variável. Limite de tamanho e truncation costumam resolver boa parte da novela. Se a memória sobe um pouco a cada step, sem parar, aí é vazamento, como guardar `loss` em lista em vez de `loss.item()`.

## Cenário 3: AKS GPU pods presos em Pending

### Sintomas

```bash
$ kubectl get pods -n ml-team
NAME                        READY   STATUS    RESTARTS   AGE
training-job-7b-xyz         0/1     Pending   0          20m
```

### Diagnóstico

```bash
$ kubectl describe pod training-job-7b-xyz -n ml-team
Events:
  Type     Reason            Age   From               Message
  ----     ------            ----  ----               -------
  Warning  FailedScheduling  18m   default-scheduler  0/12 nodes are available:
    3 node(s) had untolerated taint {sku: gpu},
    9 node(s) didn't match Pod's node affinity/selector.
    preemption: 0/12 nodes are available: 12 Preemption is not helpful for scheduling.
```

No terminal a mensagem vem em uma linha só. A parte de `preemption` diz apenas que expulsar outros pods não resolveria.

A mensagem de taint costuma entregar o problema. No Kubernetes 1.35 ela perdeu o nome do taint e virou `3 node(s) had untolerated taint(s)`. Nesse caso, veja no nó qual é:

```bash
kubectl describe node <nó> | grep -A3 Taints
# Taints:             sku=gpu:NoSchedule
```

Node pools de GPU no AKS costumam ser criados com `sku=gpu:NoSchedule`, o taint usado na documentação. Ele não vem sozinho, alguém colocou. O pod precisa da toleration correspondente.

Os outros 9 são nós de CPU, recusados porque este pod tem um `nodeSelector` para o pool de GPU. Sem o `nodeSelector`, eles apareceriam como `9 Insufficient nvidia.com/gpu`, e daria para achar que falta GPU quando o que falta é a toleration.

```bash
# Verificar se também existe problema de quota
az vm list-usage --location eastus -o table | grep -i "Standard NC\|Standard ND"

# Verificar limites de scale do node pool
az aks nodepool show --cluster-name myAKS --resource-group myRG \
  --name gpunp --query '{min:minCount, max:maxCount, current:count}'
```

### Root cause

O pod estava sem a toleration necessária. Para o scheduler, os nodes de GPU eram inelegíveis.

Outras causas comuns:
- Quota de GPU esgotada, então o cluster autoscaler não consegue subir novos nós
- Node pool já no `maxCount`, então o autoscaler até quer escalar, mas não pode
- Evento `Insufficient nvidia.com/gpu` no nó de GPU: ou outro pod já reservou a GPU, ou o device plugin não está rodando e o Kubernetes não sabe que ela existe. O texto é o mesmo nos dois casos. Confira com `kubectl get node <nó> -o jsonpath='{.status.allocatable}'`. Se `nvidia.com/gpu` não aparece na lista, olhe o device plugin. Se aparece com 1 ou mais, procure quem está usando
- Quota disponível e nó que não sobe com `AllocationFailed` ou `SkuNotAvailable`: falta capacidade na região. Quota é permissão, não é estoque

### Resolução

```yaml
# Adicionar toleration no pod spec
spec:
  tolerations:
    - key: "sku"
      operator: "Equal"
      value: "gpu"
      effect: "NoSchedule"
  containers:
    - name: training
      resources:
        limits:
          nvidia.com/gpu: 1
```

Se o problema for quota, descubra primeiro o nome exato da família na região:

```bash
az extension add --name quota

az quota list \
  --scope "/subscriptions/{sub-id}/providers/Microsoft.Compute/locations/eastus" \
  --query "[].{family:name.value,limit:properties.limit.value}" \
  -o table
```

Depois peça o aumento para a família certa, usando o nome que saiu na lista. O valor é em vCPUs, não em GPUs. Uma `NC24ads_A100_v4` tem 24 vCPUs, então 48 dá duas VMs:

```bash
az quota update \
  --resource-name "StandardNCADSA100v4Family" \
  --resource-type dedicated \
  --scope "/subscriptions/{sub-id}/providers/Microsoft.Compute/locations/eastus" \
  --limit-object value=48
```

### Prevenção

- Template todos os pods de GPU com a toleration já embutida
- Crie alerta quando a quota de GPU passar de 80%
- Deixe folga no `maxCount` do autoscaler

> Pod preso em `Pending` não gera log, porque o container nem chegou a existir. Vá em `kubectl describe pod` e leia os eventos. `kubectl logs` não vai te salvar nessa hora.

## Cenário 4: Azure OpenAI 429 storm

### Sintomas

Mais de 30% dos requests começam a voltar com HTTP 429. Usuário reclama de lentidão ou timeout.

```json
{
  "error": {
    "code": "429",
    "message": "Requests to the ChatCompletions_Create Operation under Azure OpenAI API have exceeded the token rate limit..."
  }
}
```

### Diagnóstico

Olhe o header `retry-after-ms` (ou `Retry-After`, em segundos). Ele diz quanto esperar antes da próxima tentativa. Respeite o valor em vez de inventar o seu.

Depois separe os 429 dos requests normais, e compare com os tokens por minuto:

```bash
az monitor metrics list \
  --resource "/subscriptions/{sub}/resourceGroups/{rg}/providers/Microsoft.CognitiveServices/accounts/{account}" \
  --metrics "AzureOpenAIRequests" \
  --interval PT1M \
  --aggregation Total \
  --filter "ModelDeploymentName eq 'chat-prod' and StatusCode eq '*'"
```

```bash
az monitor metrics list \
  --resource "/subscriptions/{sub}/resourceGroups/{rg}/providers/Microsoft.CognitiveServices/accounts/{account}" \
  --metrics "TokenTransaction" \
  --interval PT1M \
  --aggregation Total \
  --filter "ModelDeploymentName eq 'chat-prod'"
```

### Root cause

Deployment Standard com 80K TPM. O lançamento do produto gerou burst acima de 200K TPM. Deployment Standard aplica hard limit. O que passa do limite volta com 429.

### Resolução

1. **Imediato:** exponential backoff com jitter, num lugar só. O SDK da OpenAI já faz retry. Se você põe outro loop por cima, as tentativas se multiplicam e a tempestade piora
2. **Curto prazo:** criar um segundo deployment em outra região pra overflow
3. **Longo prazo:** avaliar PTU para carga previsível e alta

### Prevenção

- Arquitetura com múltiplos deployments e lógica explícita de roteamento no APIM
- Alertas em 80% do TPM atribuído ao deployment
- Fila no cliente com noção de tokens antes do envio
- Log de token por request pra prever pico antes de lançamento

> **429 com métrica abaixo do limite?** O limite de requests por minuto é cobrado em janelas de poucos segundos, então uma rajada estoura mesmo com o minuto tranquilo. E `max_tokens` alto demais pesa no PTU, que reserva capacidade pela estimativa antes de gerar a resposta. No Standard, a [página de quota do Learn](https://learn.microsoft.com/azure/foundry/openai/how-to/quota#understanding-rate-limits) diz que só contam os tokens de entrada e os gerados. Outras páginas do Learn ainda dizem que o `max_tokens` conta, então confira o header `x-ratelimit-remaining-tokens` no seu deployment.

## Cenário 5: P99 de inferência disparou

### Sintomas

A latência P99 salta de 200 ms pra 3 segundos. Ninguém fez deploy, ninguém mexeu em config. A frase da vez vira: "a IA tá lenta".

### Diagnóstico

```bash
# Fila no servidor de inferência? (exemplo com vLLM)
curl -s http://model-serve:8000/metrics | \
  grep -E "vllm:num_requests_(waiting|running)|vllm:.*cache_usage"

# GPU ocupada? Clock reduzido, e por quê?
nvidia-smi --query-gpu=utilization.gpu,memory.used,temperature.gpu,clocks.sm,clocks_event_reasons.active \
  --format=csv -l 2

# Container reiniciou?
kubectl get pods -n inference -w
kubectl describe pod model-serve-abc -n inference | grep -A 5 "Last State"

# Cold start? Modelo sendo recarregado?
kubectl logs model-serve-abc -n inference | grep -i "model loaded\|loading model"
# [2026-05-18 08:14:47] Model loaded in 164.2 seconds
```

Comece pela fila. Se `num_requests_waiting` está acima de zero e subindo, você não tem um problema de lentidão, tem falta de capacidade. O request passa o tempo esperando a vez, e a GPU mostra 100% como sempre mostrou.

Com 164 segundos pra carregar o modelo, cada restart do container deixa essa réplica quase 3 minutos sem responder. No gráfico, isso aparece como latência alta.

Se `Last State` mostrar `OOMKilled`, você já tem um suspeito forte. Mas isso é a memória RAM do container, não a da GPU. Falta de VRAM aparece como `CUDA out of memory` no log. Se o pod entrou em `CrashLoopBackOff`, o Kubernetes está avisando que o processo morre mais rápido do que a plataforma consegue estabilizar.

### Root cause

1. **Saturação:** chegou mais tráfego, ou os prompts ficaram maiores. Ninguém fez deploy na plataforma, mas alguém passou a mandar 20 mil tokens de contexto por request
2. **Cold start de container:** o pod foi evicted, sofreu node drain ou perdeu spot, então o modelo precisou ser recarregado do Blob Storage
3. **Thermal throttling de GPU:** raro em VM do Azure, onde a refrigeração é do datacenter, mais comum em máquina própria. Uso sustentado encosta no limite térmico, o clock cai e a latência sobe junto
4. **Noisy neighbor:** outro pod no mesmo nó está consumindo CPU, memória ou rede que o pipeline de inferência precisava

### Resolução

**Pra saturação:** escale por requests na fila, não por utilização de GPU, que fica em 100% com 1 ou com 50 na espera. Limite o tamanho do prompt e separe requests longos dos interativos.

**Pra cold start:** guarde os pesos em NVMe local, num volume que sobreviva ao restart do pod naquele nó. Um init container baixando para `emptyDir` ajuda quando o container reinicia, mas baixa tudo de novo quando o pod é recriado. Configure readiness probe que só marca `Ready` depois do modelo carregado, e uma startup probe com folga para esses 164 segundos. Sem ela, a liveness mata o container no meio da carga e você ganha um loop.

**Pra thermal throttling:** confirme pelo motivo do clock reduzido antes de culpar a temperatura. Numa VM do Azure com throttling térmico que não passa, desaloque e aloque de novo para trocar de host, e abra chamado.

**Pra noisy neighbor:** use `nodeSelector` ou taints dedicados pra isolar pods de inferência em nós exclusivos.

### Prevenção

- Alerta na fila e no tempo até o primeiro token, não só no P99 total
- Readiness probe que verifica modelo carregado, e não só container vivo
- Cache de modelo em NVMe local em vez de baixar do Blob a cada restart
- Monitoramento de temperatura de GPU com alerta proativo
- Pods de inferência em nós dedicados, sem compartilhamento desnecessário

## Leitura complementar

- [NVIDIA GPU Driver Extension for Linux](https://learn.microsoft.com/azure/virtual-machines/extensions/hpccompute-gpu-linux)
- [Azure N-series GPU driver setup for Linux](https://learn.microsoft.com/azure/virtual-machines/linux/n-series-driver-setup)
- [Use GPUs on AKS](https://learn.microsoft.com/azure/aks/use-nvidia-gpu)

## No próximo post

Se esse playbook estiver pronto antes do pager tocar, 2AM vira checklist em vez de caça ao fantasma. Troubleshooting coberto. No próximo, a conversa muda de lado: **IA para times de infra**, ou seja, IA como ferramenta pro seu próprio operacional, de AIOps até análise de logs e capacity planning.

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que reúne a série inteira em ordem de leitura.*
