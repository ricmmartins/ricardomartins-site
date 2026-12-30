---
slug: "ollama-ou-vllm"
title: "Ollama ou vLLM: qual usar e quando trocar"
description: "Ollama para uma pessoa e para máquina sem GPU, vLLM para várias requisições ao mesmo tempo. Veja o teste de fila, a conta de memória e como migrar."
date: 2027-02-04T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - ollama
  - vllm
  - llm
---

Use Ollama para uma pessoa, um notebook ou um servidor sem GPU. Use vLLM quando várias requisições chegam ao mesmo tempo e existe uma GPU para mantê-lo ocupado.

O que decide é a concorrência. Com um usuário, os dois respondem bem. Com oito, a configuração padrão do Ollama vira uma fila.

## O teste da fila

Oito requisições simultâneas, 100 tokens de resposta cada, no mesmo servidor Ollama e com o mesmo modelo. A única diferença entre as colunas é a variável `OLLAMA_NUM_PARALLEL`.

| | 1 requisição | 8, no padrão | 8, com `OLLAMA_NUM_PARALLEL=8` |
|---|---|---|---|
| Tempo total | 4,5 s | 42,1 s | 11,0 s |
| Tokens por segundo, somados | 22,3 | 19,0 | 72,9 |
| Espera pelo primeiro token, mediana | 0,3 s | 18,8 s | 1,2 s |
| Espera pelo primeiro token, pior caso | 0,3 s | 37,1 s | 1,2 s |

No padrão, o Ollama [atende uma requisição por vez](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests) em cada modelo. A oitava pessoa olhou para a tela vazia por 37 segundos. Nenhuma requisição falhou, então um monitoramento que só conta erros não mostraria nada.

Com oito vagas, a mesma máquina entregou quase quatro vezes mais tokens. Processar requisições juntas aproveita melhor o hardware, e o vLLM foi construído em volta dessa ideia.

Os números são de uma máquina com 4 vCPUs, sem GPU, com o Qwen3 0.6B em FP16. Servem para ver o efeito da fila, e não para dimensionar produção.

Para repetir no seu servidor:

```bash
curl -fsSLO https://ricardomartins.com.br/labs/ollama-ou-vllm/carga.py
ollama pull qwen3:0.6b
ollama run qwen3:0.6b ""
python3 carga.py http://localhost:11434 qwen3:0.6b 8
```

A linha do `ollama run` com aspas vazias só carrega o modelo, para o tempo de carga não entrar na medição. O script usa apenas a biblioteca padrão do Python e funciona com qualquer servidor que siga a API da OpenAI, incluindo o vLLM.

## Então basta aumentar o paralelismo do Ollama?

Para um time pequeno, muitas vezes sim. O preço é memória. O Ollama multiplica o contexto pelo número de vagas, e nesse teste o modelo carregado passou de 2,0 GB para 5,3 GB.

O vLLM trata isso de outro jeito. Ele divide o KV cache em blocos e entrega cada bloco conforme a conversa cresce, em vez de separar o contexto inteiro para cada vaga. O lote também é refeito a cada token gerado. Os dois mecanismos estão explicados em [o que é vLLM](/o-que-e-vllm/).

Em GPU, a diferença aparece com carga. A [Red Hat comparou os dois](https://developers.redhat.com/articles/2025/08/08/ollama-vs-vllm-deep-dive-performance-benchmarking) com o Llama 3.1 8B em uma A100 de 40 GB, de 1 a 256 usuários simultâneos. Ela relata pico de 793 tokens por segundo no vLLM e 41 no Ollama, sem dizer com qual configuração do Ollama saiu esse número. Com o paralelismo ajustado para 32, o vLLM continuou à frente. O teste é de agosto de 2025, com versões antigas dos dois, e a Red Hat vende produto baseado em vLLM. Use como indicação e meça com a sua carga.

## Comparação

| | Ollama | vLLM |
|---|---|---|
| Instalação | Um comando, com serviço no systemd | Contêiner ou pacote Python, com driver e CUDA compatíveis |
| Sem GPU | Funciona bem com modelos pequenos | Existe versão para CPU, mas não é o caminho comum |
| Formato do modelo | GGUF, em geral em 4 bits | Pesos do Hugging Face, em geral em FP16 ou BF16 |
| Vários modelos | Carrega e descarrega sob demanda | Um modelo base por processo |
| Requisições simultâneas | 1 por modelo no padrão | Lote dinâmico, limitado pela memória |
| Memória da GPU | Ocupa conforme o modelo e o contexto | Reserva a maior parte ao subir |
| Métricas para Prometheus | Precisa de algo por fora | Em `/metrics` |
| Autenticação | Não tem na API local | `--api-key`, simples |

Duas linhas costumam confundir quem migra.

**O formato muda a conta de memória.** Um modelo de 8B em 4 bits no Ollama ocupa perto de 5 GB. O mesmo modelo em FP16 no vLLM precisa de 16 GB só para os pesos. Se ele "cabia no Ollama e não cabe no vLLM", foi isso. O vLLM também aceita modelos quantizados, em formatos como AWQ e GPTQ. Faça a [conta de VRAM](/quanta-vram-para-rodar-llm/) antes.

**Memória cheia no vLLM é normal.** Ele reserva a GPU na subida, então 90% ocupados não indicam problema. Olhe a fila em `vllm:num_requests_waiting`.

## Quando trocar

Eu trocaria quando duas destas forem verdade:

- A espera pelo primeiro token cresce nos horários de pico, mesmo com o paralelismo ajustado.
- O serviço tem usuário de verdade e alguém é cobrado quando ele para.
- Existe uma GPU dedicada, ligada o dia todo.
- Você precisa de métricas de fila e latência para decidir quando criar outra réplica.

Se nenhuma for verdade, fique no Ollama. O vLLM traz imagem grande, subida lenta e versão de CUDA para acompanhar.

## Como migrar

Os dois falam a API da OpenAI, então a aplicação troca o endereço e o nome do modelo:

```diff
- http://localhost:11434/v1   modelo: qwen3:0.6b
+ http://localhost:8000/v1    modelo: Qwen/Qwen3-0.6B
```

Antes de virar a chave:

1. Rode o `carga.py` nos dois, com o número de usuários que você espera.
2. Compare as respostas com as suas perguntas. De 4 bits para FP16, o texto muda.
3. Confira os parâmetros próprios do Ollama, como `num_ctx`. No vLLM, o contexto é definido na subida, com `--max-model-len`.
4. Use uma `startupProbe` com prazo folgado, porque o vLLM demora mais para ficar pronto.

O comando para subir o vLLM em GPU está em [o que é vLLM](/o-que-e-vllm/#como-subir). Se você ainda não tem o Ollama rodando, comece por [LLM no seu servidor Linux](/llm-no-seu-servidor-linux/).

## O que foi testado

O teste de fila usou o Ollama 0.40.26. A imagem do vLLM 0.36.0 para CPU subiu na mesma máquina e respondeu pela mesma API, mas a cerca de 1 token por segundo. Essa máquina não representa o uso normal do vLLM, então a velocidade dele não entrou na tabela. Nada aqui foi medido em GPU.

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
