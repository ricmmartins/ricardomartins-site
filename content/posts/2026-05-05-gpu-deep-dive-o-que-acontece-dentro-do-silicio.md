---
slug: "gpu-deep-dive-o-que-acontece-dentro-do-silicio"
translationKey: "gpu-deep-dive-what-happens-inside-the-silicon"
aliases:
  - "/posts/gpu-deep-dive-o-que-acontece-dentro-do-silicio/"
title: "GPU deep dive: o que acontece dentro do silício"
description: "Por que um modelo de 14 GB não cabe numa GPU de 40 GB? Como ler nvidia-smi como um pro? Entenda arquitetura GPU, hierarquia de memória, estratégias multi-GPU e troubleshooting."
date: 2026-05-05T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - azure
  - gpu
  - nvidia
  - cuda
  - nvidia-smi
  - deepspeed
series:
  - "AI para Engenheiros de Infraestrutura"
---

Quarto post da série. No [anterior](/posts/compute-para-ai-escolhendo-o-hardware-certo/), você viu quais VMs GPU provisionar e como conectar elas. Agora a ideia é olhar **dentro** da GPU pra entender o que acontece no silício. Não pra escrever CUDA kernel, mas pra ser um troubleshooter melhor e conversar com o time de ML sem ficar no modo adivinhação.

**tl;dr:** O tamanho do checkpoint não diz quanta VRAM o treino vai consumir. Em GPU, pesos são só o começo. Gradientes, ativações e estado do otimizador é que costumam explodir a conta.

## O ticket das 2 da manhã

Slack toca às 2 da manhã. O training job do time de ML caiu de novo. O erro é uma linha:

```
CUDA out of memory. Tried to allocate 2.00 GiB
```

O lead de data science está irritado: *"O modelo tem 7 bilhões de parâmetros em FP16. Isso é só 14 GB. A A100 tem 40 GB de memória. Deveria sobrar bastante. O que está acontecendo?"*

Você entra por SSH, roda `nvidia-smi` e vê memory usage em 100%. A conta não fecha se você olhar só pros pesos. O problema é que pesos são só uma parte da história. Gradientes, estados do otimizador, ativações e, em muitos casos, uma cópia FP32 dos pesos brigam pelo mesmo espaço.

Esse post existe pra resolver exatamente esse tipo de conversa.

## Arquitetura GPU pra engenheiros de infra

Você não precisa projetar circuito. Mas precisa de um modelo mental do que está dentro da caixa, porque isso explica por que certos workloads andam bem, por que outros engasgam e por que alguns SKUs rendem muito mais do que outros no mesmo código.

### Streaming Multiprocessors (SMs)

Uma GPU é construída em cima de unidades repetidas chamadas **Streaming Multiprocessors (SMs)**. Cada SM é um processador independente com seus próprios cores, cache e hardware de scheduling. A A100 tem 108 SMs. A H100 na versão SXM, a que vai nas VMs ND, tem 132 (a versão PCIe tem 114, então confira qual das duas o SKU usa antes de comparar número).

Pense em cada SM como um pequeno andar de fábrica. Ele tem seus operários, seu armazenamento local e seu próprio capataz decidindo a ordem do trabalho.

### CUDA Cores vs. Tensor Cores

Dentro de cada SM:

- **CUDA Cores**: processadores paralelos de propósito geral. A100 = 6.912, H100 SXM = 16.896. Lidam com math de ponto flutuante e inteiros.
- **Tensor Cores**: unidades especializadas em matrix-multiply-and-accumulate. A100 = 432, H100 SXM = 528. São elas que puxam boa parte do desempenho em IA.

**Tradução infra ↔ IA:** GPU é como uma rodovia enorme com dezenas de faixas fazendo a mesma operação ao mesmo tempo. CPU é uma rodovia bem menor, mas muito melhor em curvas, desvios e decisões. Pra multiplicação de matrizes, a rodovia larga ganha.

### NVLink: a highway GPU-to-GPU

Quando você tem múltiplas GPUs no mesmo nó, elas precisam trocar dados. PCIe resolve o básico, mas training multi-GPU sério quase sempre quer **NVLink**:

| GPU | NVLink bandwidth (bidirecional) |
|-----|---------------------------------|
| A100 | 600 GB/s |
| H100 | 900 GB/s |
| B200 | 1.8 TB/s |

Verifique NVLink com:

```bash
nvidia-smi topo -m
```

Se entre duas GPUs aparecer `PIX`, `PXB`, `PHB`, `NODE` ou `SYS` em vez de `NV#`, o tráfego entre elas passa por PCIe, e nos dois últimos ainda atravessa o interconnect da CPU. Nessa hora vale conferir se o SKU escolhido realmente entrega a topologia que o time acha que comprou.

## Memória GPU: o recurso que você mais vai gerenciar

Se você só guardar uma seção desse post, guarda essa. GPU memory, e principalmente ficar sem ela, é o problema mais comum em infra de IA.

### Hierarquia de memória

| Camada | A100 Spec | H100 Spec | Analogia |
|--------|-----------|-----------|----------|
| **HBM** (High Bandwidth Memory) | 40 GB: ~1.6 TB/s, 80 GB: ~2.0 TB/s | 80 GB, 3.35 TB/s | RAM do sistema |
| **L2 Cache** | 40 MB | 50 MB | CPU L3 cache |
| **Shared Memory / L1** | Até 164 KB por SM | Até 228 KB por SM (de 256 KB combinados com o L1) | CPU L1/L2 cache |
| **Registers** | 256 KB por SM | 256 KB por SM | Registradores CPU |

**HBM** é o que o `nvidia-smi` mostra. É a memória principal da GPU, onde vivem pesos do modelo, batches, ativações e resultados intermediários.

### O que preenche a memória durante training

Cinco consumidores principais:

**1. Model Parameters (os pesos)**
Tamanho direto: parâmetros × bytes por parâmetro. 7B params em FP16 = ~14 GB.

**2. Gradients**
Um gradiente por parâmetro durante backpropagation. 7B × 2 bytes = mais ~14 GB.

**3. Master Weights**
Em muitos pipelines de mixed precision, o framework mantém uma cópia FP32 dos pesos. 7B × 4 bytes = **~28 GB**. Ela existe porque o update do otimizador costuma ser pequeno demais perto do peso: somado direto em FP16, ele some no arredondamento e o modelo para de aprender.

**4. Optimizer States**
Adam ou AdamW mantêm dois estados por parâmetro, geralmente em FP32. 7B × 4 bytes × 2 = **~56 GB**.

**5. Activations**
Resultados intermediários salvos no forward pass e reaproveitados no backward. Essa parte varia com arquitetura, sequência e **batch size**.

### A matemática que salva seu fim de semana

```
Total GPU Memory ≈ Parameters + Gradients + Master Weights + Optimizer States + Activations
```

Pro modelo de 7B do ticket:

| Componente | Cálculo | Memória |
|-----------|---------|---------|
| Parameters (FP16) | 7B × 2 bytes | ~14 GB |
| Gradients (FP16) | 7B × 2 bytes | ~14 GB |
| Master Weights (FP32) | 7B × 4 bytes | ~28 GB |
| Optimizer States (FP32, AdamW) | 7B × 4 bytes × 2 | ~56 GB |
| Activations (varia) | Faixa ilustrativa, depende de batch e sequência | ~8-20 GB |
| **Total** | | **~120-132 GB** |

Um "modelo de 14 GB" não pede 14 GB pra treinar. Nesse cenário ele pede mais de 120 GB. A100-40GB está fora do jogo desde o começo. A100-80GB também não resolve: só a parte fixa, sem nenhuma ativação, já soma 112 GB.

O `torch.autocast` puro distribui essa conta de outro jeito. Ele mantém pesos e gradientes em FP32 e só converte as operações, então fica 28 + 28 + 56, os mesmos 112 GB. Trocar FP32 por autocast alivia ativações e tempo de compute, mas não encolhe a parte fixa. Pra ela cair, o caminho é repartir estado entre GPUs, usar otimizador com estado em 8 bits ou treinar só uma fração dos pesos, como no LoRA.

> **Regra prática:** quando um ML engineer diz "o modelo tem X gigabytes", quase sempre ele está falando do checkpoint. Pra training com Adam ou AdamW, eu começo com **8x** o tamanho dos pesos em FP16 (16 bytes por parâmetro), somo as ativações e depois ajusto pelas otimizações do framework.

**Gradient checkpointing** troca compute por memória. Em vez de guardar todas as ativações do forward, o framework salva menos coisa e recomputa parte do caminho no backward. Isso costuma reduzir memória de ativações bastante, com uma penalidade de tempo de treino que varia conforme o modelo.

## Precisão: trocando memória e throughput por fidelidade numérica

| Formato | Bits | Bytes/param | Range | Use case |
|---------|------|-------------|-------|----------|
| **FP32** | 32 | 4 | ±3.4 × 10³⁸ | Full-precision training, master weights |
| **TF32** | 19* | 4 (armazenado) | = FP32 | Matmul em A100+, quando o framework habilita |
| **BF16** | 16 | 2 | ±3.4 × 10³⁸ | Preferido pra training |
| **FP16** | 16 | 2 | ±65.504 | Training com loss scaling, inference |
| **INT8** | 8 | 1 | -128 a 127 | Inference quantizada |
| **INT4** | 4 | 0.5 | -8 a 7 | Inference agressivamente quantizada |

\* O TF32 usa 19 bits só dentro do tensor core. O dado continua ocupando 32 bits na memória, então ele acelera e não economiza VRAM. No PyTorch, matmul FP32 roda em precisão cheia por padrão, e é `torch.set_float32_matmul_precision("high")` que libera o TF32. Vale perguntar isso antes de concluir que a A100 nova está lenta.

**BF16** virou o ponto de equilíbrio mais comum no training moderno. Ele mantém o range do FP32 e corta a memória pela metade, pagando com menos bits de mantissa que o FP16. O FP16 tem o problema oposto: gradiente pequeno vira zero, e por isso ele precisa de loss scaling.

**INT8** e **INT4** entram mais na fase de inference. Você treina em BF16 ou FP16, depois quantiza pra reduzir memória e aumentar throughput, aceitando alguma perda de qualidade.

**Tradução infra ↔ IA:** pensa em precisão como formato de imagem. FP32 é o RAW. BF16 é um JPEG de alta qualidade. INT4 já é thumbnail. Em cada etapa você decide se quer mais fidelidade ou mais velocidade.

## Estratégias multi-GPU

Quando o modelo não cabe numa GPU, ou quando o training levaria dias demais, entra o mundo multi-GPU.

### Data Parallelism (DP)

Você replica o modelo inteiro em cada GPU. Cada GPU processa um batch diferente. Depois de cada step, as GPUs sincronizam gradientes via **all-reduce**. Em workload bem balanceado, o ganho pode chegar perto do linear.

O lado ruim é óbvio: cada GPU precisa segurar o modelo inteiro, os gradientes e os estados do otimizador.

### DeepSpeed ZeRO: o destruidor de limites de memória

| Stage | O que é particionado | Efeito prático |
|-------|----------------------|----------------|
| **ZeRO-1** | Optimizer states e, em muitos casos, master weights | Corta a parte mais cara da memória persistente |
| **ZeRO-2** | Optimizer states + gradients | Reduz também a fatia de gradientes |
| **ZeRO-3** | Optimizer states + gradients + parameters | Sharda praticamente tudo que era replicado |

Voltando ao exemplo de 7B: training com AdamW numa GPU pede mais de 120 GB. Com 8 GPUs e ZeRO-3, a parte persistente cai pra algo perto de **14 GB por GPU**. Some ativações e você ainda fica, dependendo do batch, na faixa de **22 a 34 GB por GPU**. Agora uma A100-40GB já passa a fazer sentido.

### FSDP (Fully Sharded Data Parallel)

FSDP é a resposta nativa do PyTorch pro mesmo problema. A lógica é parecida com ZeRO-3: particionar parâmetros, gradientes e estados do otimizador. Do ponto de vista de infra, os requisitos são muito próximos.

### Pipeline Parallelism (PP)

Aqui você divide o modelo por camadas: GPU 0 fica com um pedaço, GPU 1 com outro, e assim por diante. Cada GPU segura só uma fração dos pesos. O problema é que aparecem **pipeline bubbles**, quando parte das GPUs fica esperando dado passar pela fila.

### Tensor Parallelism (TP)

Esse é o nível mais granular. Você divide a própria camada entre GPUs. Funciona muito bem quando a interconexão é rápida. **NVLink aqui deixa de ser luxo e vira requisito prático**.

### 3D Parallelism (modelos 100B+)

Combina os três:
- **TP** dentro do nó
- **PP** entre poucos nós
- **DP** com ZeRO entre muitos nós

É o tipo de composição que aparece em LLMs gigantes.

| Model Size | Estratégia | GPUs | Rede necessária |
|-----------|-----------|------|----------------|
| < 1B params | GPU única ou DP | 1-8 | PCIe OK |
| 1-10B params | DP + ZeRO-2 | 4-16 | NVLink preferido |
| 10-70B params | ZeRO-3 / FSDP | 8-64 | NVLink + InfiniBand |
| 70-200B+ params | 3D Parallelism | 64-512+ | NVLink + InfiniBand obrigatórios |

## A stack de software NVIDIA

Boa parte das sessões de debugging de GPU termina em compatibilidade de software. A stack é em camadas, e cada camada depende da de baixo:

```
Código do modelo (script de training)
    ↓
Framework (PyTorch 2.x, TensorFlow, JAX)
    ↓
cuDNN (primitivas DL otimizadas) + NCCL (multi-GPU)
    ↓
CUDA Toolkit (libraries, runtime, compiler)
    ↓
NVIDIA Driver (kernel module -> hardware GPU)
    ↓
Hardware GPU (A100, H100, etc.)
```

Se alguma peça sai do lugar, você vê desde mensagem críptica até crash silencioso.

**O escape hatch dos containers:** imagens NVIDIA NGC, como `nvcr.io/nvidia/pytorch`, já empacotam uma combinação testada de CUDA, cuDNN, NCCL e framework. O driver fica de fora. Ele é do host, e o NVIDIA Container Toolkit só o expõe pra dentro do container. Uma imagem com CUDA mais nova do que o driver suporta falha mesmo estando certa por dentro:

```bash
# Pull container oficial NVIDIA PyTorch (releases mensais)
docker pull nvcr.io/nvidia/pytorch:26.11-py3

# Rodar com acesso GPU
docker run --gpus all -it nvcr.io/nvidia/pytorch:26.11-py3
```

**Dica de troubleshooting:** as três versões que eu sempre coleto primeiro são estas:

```bash
# Versão do driver + max CUDA suportada
nvidia-smi

# CUDA Toolkit instalado (só importa pra quem compila extensão)
nvcc --version

# CUDA que o PyTorch traz + arquiteturas de GPU que o binário cobre
python -c "import torch; print(torch.version.cuda, torch.cuda.get_arch_list())"
```

Elas não precisam ser iguais. O `CUDA Version` do `nvidia-smi` é o teto que o driver suporta, não o que está instalado. O pacote do PyTorch traz o próprio runtime CUDA, então `nvcc` ausente ou diferente é normal. O suspeito forte aparece quando o PyTorch usa uma versão major de CUDA mais nova que a do driver, e a saída é atualizar o driver ou usar um build mais antigo do framework.

## Lendo nvidia-smi como um pro

`nvidia-smi` é o `top` do mundo GPU. Uma saída ilustrativa, no meio de um training:

```
+-----------------------------------------------------------------------------------------+
| NVIDIA-SMI 535.161.08    Driver Version: 535.161.08    CUDA Version: 12.2               |
|-----------------------------------------+------------------------+----------------------|
| GPU  Name                 Persistence-M | Bus-Id          Disp.A | Volatile Uncorr. ECC |
| Fan  Temp   Perf          Pwr:Usage/Cap |          Memory-Usage  | GPU-Util  Compute M. |
|=========================================+========================+======================|
|   0  NVIDIA A100-SXM4-80GB         On   | 00000001:00:00.0  Off  |                    0 |
| N/A   58C    P0             318W / 400W |  71458MiB / 81920MiB   |     94%      Default |
+-----------------------------------------+------------------------+----------------------+
```

### Campos que importam

| Campo | O que significa | Saudável (training) | Problemático |
|-------|----------------|---------------------|-------------|
| **GPU-Util** | % do tempo com pelo menos um kernel rodando | 85-100% | Abaixo de 50% |
| **Memory-Usage** | HBM usada | 70-95% | 100% com OOM ou muito baixa com GPU ociosa |
| **Temp** | Temperatura °C | Estável sob carga | Perto do limite de slowdown (`nvidia-smi -q -d TEMPERATURE`) |
| **Pwr:Usage/Cap** | Consumo vs. limite | 60-90% do cap | Muito baixo com job ativo |
| **Perf** | Performance state | P0 | P2+ durante job ativo |
| **ECC Errors** | Erros de memória não corrigidos | 0 | Qualquer valor > 0 pede investigação |
| **Persistence-M** | Driver persistente | On | Off em hosts dedicados a GPU |

O campo que mais engana é o GPU-Util. Ele mede tempo com algum kernel em execução, não quanto da GPU esse kernel ocupa. Um kernel pequeno, em poucos SMs, mostra 100% do mesmo jeito. Por isso eu olho o consumo junto: 100% de GPU-Util com potência bem abaixo do cap indica GPU ocupada fazendo pouco. Pra ver o uso real, as métricas de profiling do DCGM mostram a fração de SMs, de tensor cores e de memória ativos.

### Comandos essenciais

```bash
# Snapshot básico (90% do uso)
nvidia-smi

# Monitoramento contínuo (refresh a cada 5s)
nvidia-smi -l 5

# Output CSV pra scripting e dashboards
nvidia-smi --query-gpu=name,temperature.gpu,utilization.gpu,utilization.memory,memory.total,memory.used --format=csv

# Monitoramento compacto em tempo real
nvidia-smi dmon -s u

# Topologia GPU: verificar NVLink
nvidia-smi topo -m

# Checar erros ECC (saúde do hardware)
nvidia-smi --query-gpu=ecc.errors.uncorrected.volatile.total --format=csv

# Row remapping: reparo pendente ou esgotado (A100+)
nvidia-smi -q -d ROW_REMAPPER

# Listar processos GPU
nvidia-smi pmon -s u -c 1
```

## Os 7 problemas de GPU que você vai encontrar

### 1. CUDA Out of Memory (OOM)

```
torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB
```

**Fixes, em ordem prática:** BF16 / mixed precision, se ainda não estiver ligado -> reduzir batch size (com gradient accumulation pra manter o batch efetivo) -> gradient checkpointing -> ZeRO-2 ou ZeRO-3 -> GPU maior.

Os três primeiros atacam ativações. Se a parte fixa já não cabe, como no ticket, eles não resolvem e a conversa pula pra ZeRO. Antes de mexer em qualquer coisa, leia o resto da mensagem de erro: ela separa memória alocada de memória reservada e não alocada. Quando a segunda é grande, o problema é fragmentação, e `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` pode bastar.

### 2. CUDA Version Mismatch

```
CUDA error: no kernel image is available for execution on the device
```

Apesar do nome que costuma receber, esse erro não acusa o driver. Ele diz que o binário não tem código compilado pra arquitetura daquela GPU, o que acontece com GPU nova e PyTorch antigo, ou GPU antiga que o build já deixou de cobrir.

**Fix:** comparar a GPU com `torch.cuda.get_arch_list()` e trocar o build do framework ou recompilar a extensão. Quando o driver é que está velho, a mensagem é outra: `The NVIDIA driver on your system is too old`.

### 3. GPU Not Found

```
NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.
```

**Fix:** verifique SKU da VM, status da VM Extension, reboot e, se necessário, reinstalação do driver.

### 4. ECC Errors (falha de hardware)

```bash
nvidia-smi --query-gpu=ecc.errors.uncorrected.volatile.total --format=csv
nvidia-smi -q -d ROW_REMAPPER
```

Um erro não corrigido derruba o processo que usava aquela página, mas não condena a GPU. Da A100 em diante, o hardware troca a linha de memória ruim por uma reserva (row remapping), e a troca só vale depois de um reset da GPU. Com `Pending` em Yes, drene o nó, resete ou reinicie a VM e valide. Com `Remapping Failure Occurred` em Yes, o reparo não foi possível, e aí é ticket no Azure pra troca.

VM com GPU não tem live migration, então manutenção de host significa downtime. É o checkpoint que define quanto trabalho você perde.

### 5. Thermal Throttling

O clock cai, o throughput vai junto e o GPU-Util continua alto, porque o kernel segue rodando, só que mais devagar. O limite de temperatura muda por modelo, então em vez de decorar um número, pergunte pra GPU por que o clock caiu:

```bash
nvidia-smi -q -d PERFORMANCE,TEMPERATURE,CLOCK
```

`SW Power Cap` ativo sob carga pesada é comum: a GPU encostou no limite de potência. `HW Thermal Slowdown` ou `SW Thermal Slowdown` ativos indicam refrigeração. Em cloud isso vira chamado pro provedor, com essa saída anexada.

### 6. Low GPU Utilization

GPU-Util abaixo de 50% durante training ativo costuma apontar pra **data starvation**. Confirme antes de mexer: rode alguns steps com um batch sintético já na memória da GPU. Se a utilização sobe, o gargalo está no input. Se não sobe, procure sincronização entre GPUs, checkpoint síncrono ou código que volta pra CPU a cada step. Fixes comuns pro input: aumentar `DataLoader.num_workers`, usar `pin_memory=True`, mover cache pra NVMe local e revisar formato do dataset.

### 7. NVLink Not Detected

`nvidia-smi topo -m` mostra `PHB` ou `PIX` em vez de `NV#`. Vale revisar se o ambiente está em ND-series mesmo. NC e NV não entregam a malha de 8 GPUs com NVLink e NVSwitch das ND.

## Gerações de GPU no Azure

| Geração | GPU | Azure VM | HBM | NVLink | InfiniBand |
|---------|-----|----------|-----|--------|------------|
| Volta (2017) | V100 | NC v3 (aposentada) / ND v2 | 16/32 GB | Só ND v2 | 100 Gb/s por VM, só ND v2 |
| Ampere (2020) | A100 | ND A100 v4 / NC A100 v4 | 40/80 GB | 600 GB/s nas ND | 200 Gb/s por GPU, só ND |
| Hopper (2022) | H100 / H200 | ND H100 v5 / ND H200 v5 | 80 / 141 GB | 900 GB/s | 400 Gb/s por GPU |
| Blackwell (2024) | GB200 | ND GB200 v6 | 192 GB | 1.8 TB/s | 400 Gb/s por GPU |
| Blackwell Ultra (2025) | GB300 | ND GB300 v6 | 288 GB | 1.8 TB/s | 800 Gb/s por GPU |

Nas ND GB200 v6 e GB300 v6 a VM tem 4 GPUs, não 8, e o domínio de NVLink passa da VM e cobre o rack. Quem pede "um nó" pensando em 8 GPUs precisa refazer a conta de cota e de scheduling.

Cada geração trouxe mais bandwidth de memória e novos formatos de precisão. Ampere colocou TF32 no jogo. Hopper trouxe FP8 e Transformer Engine. Blackwell empurra isso ainda mais, com mais memória por GPU e foco claro em modelos gigantes.

## Fechando o loop

Quando o próximo ticket de OOM aparecer às 2 da manhã, a conta já fica mais simples: você não vai olhar só pro tamanho do modelo. Vai olhar pro batch size, pras ativações, pro otimizador e pra estratégia de paralelismo.

## Leitura complementar

- [NVIDIA GPU Driver Extension para Linux](https://learn.microsoft.com/azure/virtual-machines/extensions/hpccompute-gpu-linux)
- [ND A100 v4 size series](https://learn.microsoft.com/azure/virtual-machines/sizes/gpu-accelerated/ndasra100v4-series)
- [ND H100 v5 size series](https://learn.microsoft.com/azure/virtual-machines/sizes/gpu-accelerated/ndh100v5-series)
- [ND GB200 v6 size series](https://learn.microsoft.com/azure/virtual-machines/sizes/gpu-accelerated/nd-gb200-v6-series)
- [Row remapping em GPUs NVIDIA](https://docs.nvidia.com/deploy/a100-gpu-mem-error-mgmt/row-remapping.html)

## No próximo post

Agora que você entende o que acontece dentro da GPU, incluindo arquitetura, memória, stack de software e debugging, faz sentido automatizar o resto. No próximo post eu vou falar sobre **Infrastructure as Code pra IA**: como templatear clusters GPU, endpoints de inference e pipelines de training de forma reproduzível, versionada e auditável.

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que reúne a série inteira em ordem de leitura.*
