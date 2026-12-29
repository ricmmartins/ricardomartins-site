---
slug: "o-que-e-vllm"
title: "O que é vLLM e quando usar em produção"
description: "O que é vLLM, como o continuous batching e o PagedAttention aproveitam melhor a GPU, quando usar em vez de Ollama ou de uma API pronta, e o que monitorar."
date: 2027-01-04T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - vllm
  - llm
  - kubernetes
  - observabilidade
---

vLLM é um servidor de inferência open source para LLMs. Ele carrega o modelo na GPU e o expõe por uma API compatível com a da OpenAI. O projeto nasceu na UC Berkeley e hoje é mantido pela comunidade.

Para quem vem de infra, pense em um servidor de aplicação especializado em um recurso caro. O trabalho dele é manter a GPU ocupada enquanto várias requisições de tamanhos diferentes chegam ao mesmo tempo.

## O problema que ele resolve

Um LLM gera um token por vez. Uma resposta pode ter 20 tokens e a do lado, 2.000. Se o servidor monta um lote fixo e espera todas terminarem, a requisição curta fica presa à longa, e a GPU trabalha cada vez mais vazia até o fim do lote.

O vLLM usa duas técnicas para evitar isso.

**Continuous batching.** O lote é refeito a cada passo de geração. Quando uma resposta termina, outra requisição da fila entra no lugar, sem esperar as demais. É a diferença entre um ônibus que só parte cheio e uma escada rolante.

**PagedAttention.** O KV cache, que guarda o contexto de cada conversa, é dividido em blocos alocados sob demanda. A ideia é a mesma da memória virtual com páginas. Reservar o contexto máximo para cada requisição desperdiça memória, e memória é o que limita quantas cabem juntas.

## Como subir

Com uma GPU NVIDIA, o driver e o NVIDIA Container Toolkit instalados:

```bash
docker run --runtime nvidia --gpus all \
  -v ~/.cache/huggingface:/root/.cache/huggingface \
  -p 8000:8000 --ipc=host \
  vllm/vllm-openai:latest \
  --model Qwen/Qwen3-0.6B
```

Esse é o exemplo da [documentação](https://docs.vllm.ai/en/stable/deployment/docker/), com um modelo pequeno. Em produção, troque `latest` por uma versão fixa. Os padrões mudam entre versões, e você não quer descobrir isso em um restart.

Para testar:

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model": "Qwen/Qwen3-0.6B",
       "messages": [{"role": "user", "content": "O que é um taint no Kubernetes?"}]}'
```

Como a API segue o formato da OpenAI, uma aplicação que já usa o SDK normalmente só troca a URL base e o nome do modelo.

Esse comando sobe a API sem autenticação. Não exponha a porta 8000 para fora. Coloque um gateway na frente ou, no mínimo, configure `--api-key` e restrinja a rede.

## vLLM, Ollama ou uma API pronta?

| Situação | Eu começaria por |
|---|---|
| Testar um modelo no notebook | Ollama |
| Aplicação com uso baixo ou irregular | API pronta, como Azure OpenAI |
| Modelo aberto, várias requisições simultâneas, uso constante | vLLM |
| Exigência de rodar em ambiente próprio | vLLM |
| Ninguém no time para operar GPU | API pronta |

A última linha pesa mais do que parece. Com vLLM, o custo por token pode cair, mas driver, capacidade, atualização de modelo e plantão passam a ser seus. Uma GPU ligada 24 horas para atender dez perguntas por dia sai cara de qualquer jeito.

## Os parâmetros que importam no começo

| Parâmetro | O que controla |
|---|---|
| `--max-model-len` | Contexto máximo por requisição |
| `--max-num-seqs` | Quantas requisições rodam juntas |
| `--gpu-memory-utilization` | Fração da GPU que a instância pode usar |
| `--tensor-parallel-size` | Em quantas GPUs dividir o modelo |

Os três primeiros disputam a mesma memória. Aumentar o contexto reduz quantas requisições cabem juntas. Antes de mexer, faça a [conta de VRAM](/quanta-vram-para-rodar-llm/).

## O que monitorar

O vLLM expõe métricas do Prometheus em `/metrics`. Eu começaria com cinco:

| Métrica | O que ela conta |
|---|---|
| `vllm:num_requests_waiting` | Fila. Se cresce e não volta, falta capacidade |
| `vllm:num_requests_running` | Requisições em execução agora |
| `vllm:kv_cache_usage_perc` | Ocupação do KV cache. Perto de 1, acabou o espaço para contexto |
| `vllm:time_to_first_token_seconds` | Espera até a primeira palavra. É o que o usuário sente |
| `vllm:num_preemptions` | Requisições interrompidas por falta de KV cache |

No Prometheus, contadores como o último aparecem com o sufixo `_total`.

Utilização da GPU engana como sinal de escala. Ela pode ficar em 100% com o servidor saudável e continuar em 100% com cem pessoas na fila. Para decidir quando criar outra réplica, a fila e o tempo até o primeiro token dizem mais.

## No Kubernetes

Três cuidados evitam boa parte das surpresas:

- **O pod demora a ficar pronto.** Ele baixa e carrega gigabytes antes de responder. Use `startupProbe` em `/health` com prazo folgado, senão o Kubernetes reinicia o pod no meio da carga.
- **O modelo não deve ser baixado a cada restart.** Guarde os pesos em um volume.
- **O nó precisa anunciar a GPU.** Se o pod nem começa, veja [pod com GPU em Pending](/pod-gpu-pending-kubernetes-como-resolver/).

E se ele cair por memória depois de no ar, o caminho está em [CUDA out of memory](/cuda-out-of-memory-como-resolver/).

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
