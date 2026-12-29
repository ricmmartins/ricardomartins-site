---
slug: "cuda-out-of-memory-como-resolver"
title: "CUDA out of memory: como resolver e descobrir a causa"
description: "Como resolver o erro CUDA out of memory: leia a mensagem, identifique em que momento o job cai e aplique a correção certa no treino, no fine-tuning ou no vLLM."
date: 2026-12-29T16:30:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - nvidia
  - cuda
  - troubleshooting
  - vllm
---

Para tirar o job do chão agora, reduza o batch por GPU e compense com acumulação de gradiente. Se não bastar, ligue o activation checkpointing. Se é inferência com vLLM, limite o contexto e a concorrência.

Isso resolve muitos casos, mas não diz por que a memória acabou. O momento em que o erro aparece diz bastante, e é por ele que eu começaria.

**tl;dr:** Veja se outro processo está usando a GPU, anote em que passo o job cai e só então mexa em parâmetro. `torch.cuda.empty_cache()` raramente resolve, e o tamanho do modelo em disco não diz quanta memória o treino precisa.

## O que a mensagem está dizendo

O texto muda um pouco entre versões do PyTorch, mas a estrutura é esta:

```
torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB.
GPU 0 has a total capacity of 79.15 GiB of which 1.08 GiB is free.
Of the allocated memory 76.50 GiB is allocated by PyTorch,
and 921.60 MiB is reserved by PyTorch but unallocated.
```

| Campo | O que significa |
|---|---|
| `Tried to allocate` | O pedido que não coube. É a gota d'água, não o consumo total |
| `total capacity` | Memória total da placa |
| `allocated by PyTorch` | Ocupado por tensores vivos agora |
| `reserved but unallocated` | Memória que o PyTorch segurou e não está usando |

Se `allocated` está perto do total, falta memória de verdade. Se `reserved but unallocated` é grande, desconfie de fragmentação, que tem outra correção.

## Primeiro, veja quem está na GPU

```bash
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
```

Um notebook esquecido ou um treino que morreu pela metade pode estar segurando a placa. Encerre o processo se for seu. Em máquina compartilhada, confirme com o dono antes.

O `nvidia-smi` também conta como usada a memória que o PyTorch guardou em cache. Por isso o número dele costuma ser maior que o de `torch.cuda.memory_allocated()`.

## Em que momento o job cai

| Quando aparece | Causa provável | Onde mexer |
|---|---|---|
| Ao carregar o modelo | Os pesos não cabem, ou há outro processo na GPU | Precisão, quantização ou GPU maior |
| No primeiro passo de treino | Gradientes, ativações e otimizador não entraram na conta | Batch, checkpointing ou LoRA |
| Em passos aleatórios, depois de rodar bem | Chegou uma sequência mais longa | Tamanho máximo da sequência |
| A memória cresce a cada passo | Algum tensor está sendo guardado com o grafo | O código do loop |
| Na inferência, quando sobe o tráfego | O KV cache cresce com contexto e concorrência | Limites do servidor de inferência |

O terceiro caso confunde bastante, porque "funcionou nos primeiros 500 passos". Funcionou porque os primeiros textos eram curtos.

No quarto, o suspeito clássico é acumular a loss para fazer log:

```python
total_loss += loss          # guarda o grafo inteiro de cada passo
total_loss += loss.item()   # guarda só o número
```

## Faça a conta antes de pedir outra GPU

Um modelo de 7 bilhões de parâmetros em BF16, treinado por completo com AdamW:

| Componente | Conta | Memória |
|---|---|---|
| Pesos | 7B × 2 bytes | 14 GB |
| Gradientes | 7B × 2 bytes | 14 GB |
| Estados do otimizador (FP32) | 7B × 8 bytes | 56 GB |
| Ativações | Depende do batch e da sequência | Variável |
| **Total** | | **84 GB + ativações** |

O "modelo de 14 GB" não treina em uma placa de 80 GB desse jeito. Se o framework ainda mantiver uma cópia dos pesos em FP32, some mais 28 GB. Nenhum ajuste de batch resolve essa parte, porque pesos, gradientes e otimizador não dependem do batch.

## Como resolver no treino e no fine-tuning

Com o Trainer do Hugging Face, os três ajustes principais ficam assim:

```python
from transformers import TrainingArguments

args = TrainingArguments(
    output_dir="saida",
    per_device_train_batch_size=2,
    gradient_accumulation_steps=4,   # batch efetivo por GPU continua 8
    activation_checkpointing=True,   # recalcula ativações no backward
    bf16=True,                       # a GPU precisa suportar BF16
)
```

Se você copiou `gradient_checkpointing=True` de algum tutorial, é a mesma coisa. O nome virou alias obsoleto no Transformers e sai na versão 6. Em versões mais antigas, só o nome antigo funciona.

O que cada ajuste custa:

- **Batch menor com acumulação:** menos memória de ativação, treino um pouco mais lento.
- **Activation checkpointing:** a [documentação do Transformers](https://huggingface.co/docs/transformers/main_classes/trainer) fala em cerca de 20% mais lento.
- **Limitar a sequência:** resolve o erro em passos aleatórios, mas corta texto. Olhe a distribuição de tamanhos do dataset antes de escolher o limite.
- **LoRA:** treina uma fração pequena dos parâmetros. É a saída quando a conta de 84 GB não fecha, desde que um adaptador atenda ao seu caso.

Se precisa treinar o modelo inteiro e ele não cabe, o caminho é dividir entre GPUs com FSDP ou DeepSpeed ZeRO. Expliquei as opções no [GPU deep dive](/gpu-deep-dive-o-que-acontece-dentro-do-silicio/).

## Quando o problema é fragmentação

Se sobrou bastante memória `reserved but unallocated`, teste isto antes de iniciar o processo:

```bash
export PYTORCH_ALLOC_CONF=expandable_segments:True
```

A opção deixa o alocador crescer um bloco existente em vez de criar um novo a cada pedido. Ela ajuda quando o tamanho das alocações varia muito e ainda é marcada como experimental na [documentação do PyTorch](https://docs.pytorch.org/docs/stable/notes/cuda.html). `PYTORCH_CUDA_ALLOC_CONF`, que aparece em quase todo tutorial, é o nome antigo e continua aceito por compatibilidade.

Já o `torch.cuda.empty_cache()` devolve o cache ocioso para outros programas da GPU. Ele não libera tensor em uso e não aumenta a memória disponível para o próprio PyTorch.

## Como resolver no vLLM

Na inferência não há gradiente nem otimizador. O que cresce é o KV cache, que guarda o contexto de cada requisição em andamento.

```bash
vllm serve SEU_MODELO \
  --gpu-memory-utilization 0.85 \
  --max-model-len 8192 \
  --max-num-seqs 64
```

Use esses números como ponto de partida e ajuste com carga real. `--max-model-len` limita o contexto, `--max-num-seqs` limita quantas requisições rodam juntas e `--gpu-memory-utilization` define a fração da placa que aquela instância pode usar. O padrão dessa última já mudou entre versões, então prefira declarar o valor.

O limite vale por instância. Duas instâncias na mesma GPU com 0.85 cada não cabem.

Se ainda faltar memória, a [documentação do vLLM](https://docs.vllm.ai/en/stable/configuration/conserving_memory/) também cobre quantização e divisão do modelo entre GPUs.

## No Kubernetes, não confunda com OOMKilled

`OOMKilled` quer dizer que o container passou do limite de RAM definido em `resources.limits.memory`. `CUDA out of memory` é a memória da placa e aparece no log da aplicação. Aumentar o limite de RAM do pod não dá um byte a mais de VRAM.

```bash
kubectl describe pod NOME_DO_POD   # procure por OOMKilled
kubectl logs NOME_DO_POD --previous # procure por CUDA out of memory
```

## Para não voltar a acontecer

Registre o pico de memória nos primeiros passos e force um batch com as sequências mais longas logo no início. É melhor cair no minuto 1 do que na hora 6.

```python
torch.cuda.reset_peak_memory_stats()
# rode um passo de treino com o maior batch esperado
print(f"pico: {torch.cuda.max_memory_allocated() / 1024**3:.1f} GiB")
```

Se o pico já passa de 90% da placa no teste, eu não deixaria rodando de madrugada sem ninguém olhando.

Outros incidentes, como driver quebrado, pod em `Pending` e 429, estão no [playbook de troubleshooting](/troubleshooting-playbook-os-incidentes-que-vao-te-acordar-as-2am/).

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
