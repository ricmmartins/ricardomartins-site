---
slug: "llm-no-seu-servidor-linux"
title: "Como rodar um LLM no seu servidor Linux com Ollama"
description: "Instale o Ollama no Linux, rode um LLM sem GPU, chame pela API, ajuste o systemd e evite deixar a porta 11434 aberta na internet. Com medições em CPU."
date: 2027-02-02T08:00:00-05:00
categories:
  - AI
  - Linux
tags:
  - ai
  - infraestrutura
  - gpu
  - linux
  - ollama
  - llm
---

Dá para rodar um LLM em um servidor Linux comum, sem GPU, com dois comandos:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama run qwen3.5:4b
```

O primeiro instala o [Ollama](https://docs.ollama.com/linux) e cria um serviço no systemd. O segundo baixa um modelo de 4 bilhões de parâmetros, com pouco mais de 3 GB, e abre uma conversa no terminal.

Em uma máquina com 4 vCPUs e 16 GB de RAM, esse modelo gera perto de 6 tokens por segundo. Uma resposta de duas frases leva uns 15 segundos. Serve para estudar, automatizar tarefas sem pressa e testar uma integração. Não serve para um chat com várias pessoas.

## Qual modelo cabe

Sem GPU, o modelo fica na memória RAM. Olhe a coluna `available` do `free -h` e compare com o tamanho do arquivo:

| Modelo | Tamanho do download | Eu usaria com |
|---|---|---|
| `qwen3.5:2b` | cerca de 2,7 GB | 8 GB de RAM |
| `qwen3.5:4b` | cerca de 3,4 GB | 8 GB, com pouca coisa rodando, ou 16 GB |
| `qwen3.5:9b` | cerca de 6,6 GB | 16 GB de RAM |
| `qwen3.5:27b` | cerca de 17 GB | GPU de 24 GB |

Os tamanhos são da [biblioteca do Ollama](https://ollama.com/library/qwen3.5) e mudam quando o modelo é atualizado. O 27b até carrega em um servidor com 32 GB de RAM, mas a resposta sai devagar demais para conversar.

Além do arquivo, conte a memória do contexto. No teste, o 4b ocupou 3,6 GB com 4.096 tokens de contexto e 3,8 GB com 8.192. Em modelos maiores essa parte pesa bem mais, e a conta está em [quanta VRAM para rodar um LLM](/quanta-vram-para-rodar-llm/).

## Meça a velocidade

```bash
ollama run qwen3.5:4b --think=false --verbose "O que o comando ss -tlnp mostra? Responda em duas frases."
```

O `--verbose` mostra os tempos no final:

```
load duration:        54.648335369s
prompt eval rate:     47.44 tokens/s
eval count:           88 token(s)
eval rate:            5.85 tokens/s
```

O `eval rate` é a velocidade da resposta. O `load duration` é o tempo para levar o modelo do disco para a memória, e só aparece alto na primeira chamada. Aqui foram 54 segundos com o disco frio.

O `--think=false` desliga o raciocínio. Sem ele, o modelo escreve um rascunho antes de responder, e em CPU você espera por esse rascunho inteiro.

## Chame pela API

O serviço escuta em `127.0.0.1:11434` e aceita o formato da OpenAI:

```bash
curl http://localhost:11434/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model": "qwen3.5:4b",
       "reasoning_effort": "none",
       "messages": [{"role": "user", "content": "O que é um inode? Uma frase."}]}'
```

Cuidado ao combinar raciocínio com `max_tokens` baixo. Sem o `reasoning_effort` e com `max_tokens` em 60, a mesma pergunta voltou com HTTP 200, `finish_reason: "length"` e o campo `content` vazio. O modelo gastou os 60 tokens pensando. Se a sua aplicação recebe resposta em branco, olhe o `finish_reason` antes de culpar a rede.

## Ajuste o serviço

As configurações são variáveis de ambiente. Não edite o arquivo criado pelo instalador, porque uma atualização pode reescrevê-lo. Use um override:

```bash
sudo systemctl edit ollama
```

```ini
[Service]
Environment="OLLAMA_CONTEXT_LENGTH=8192"
Environment="OLLAMA_KEEP_ALIVE=30m"
Environment="OLLAMA_NO_CLOUD=1"
```

```bash
sudo systemctl restart ollama
journalctl -u ollama -e
```

| Variável | Por que mexer |
|---|---|
| `OLLAMA_CONTEXT_LENGTH` | Em máquina sem GPU ou com menos de 24 GiB de VRAM, o padrão é 4.096 tokens. É pouco para mandar um log ou um documento |
| `OLLAMA_KEEP_ALIVE` | O modelo sai da memória depois de 5 minutos parado, e a próxima chamada paga a carga de novo |
| `OLLAMA_NO_CLOUD` | Desliga os modelos hospedados na nuvem do Ollama. Útil quando o motivo de rodar em casa é o dado não sair |

No log, procure `Ollama cloud disabled: true` para confirmar a última.

## Não abra a porta 11434

A API local do Ollama [não tem autenticação](https://docs.ollama.com/api/authentication). Quem alcança a porta usa o seu processador, lista os modelos e pode apagá-los.

Muito tutorial manda trocar `OLLAMA_HOST` para `0.0.0.0`. Em um servidor com IP público, isso publica a API para a internet se o firewall não barrar. Para acessar do seu notebook, um túnel SSH resolve sem mudar nada no servidor:

```bash
ssh -N -L 11434:localhost:11434 usuario@servidor
```

Enquanto ele estiver aberto, `http://localhost:11434` no notebook chega ao servidor. Se outras pessoas ou aplicações vão usar, coloque na frente um proxy com TLS e autenticação e mantenha o Ollama em `127.0.0.1`.

Com Docker, o cuidado muda de lugar. O `-p 11434:11434` publica em todas as interfaces e [passa por cima das regras do ufw](https://docs.docker.com/engine/network/packet-filtering-firewalls/#docker-and-ufw). Prenda no endereço local:

```bash
docker run -d --name ollama -v ollama:/root/.ollama \
  -p 127.0.0.1:11434:11434 ollama/ollama:0.40.26
```

## Se você tem GPU

Com o driver da NVIDIA funcionando no `nvidia-smi`, o Ollama usa a placa sozinho. Para conferir, veja o que ele encontrou ao subir:

```bash
journalctl -u ollama | grep "inference compute"
```

Em uma máquina sem GPU, a linha traz `library=cpu`. Com GPU, traz a placa e a memória dela.

O `ollama ps` também tem uma coluna `PROCESSOR`, mas não decida só por ela. Na versão 0.40.26, em uma máquina sem nenhuma GPU, ela mostrou isto (com algumas colunas cortadas):

```
NAME          SIZE      PROCESSOR          CONTEXT
qwen3.5:4b    3.8 GB    27%/73% CPU/GPU    8192
```

O log do mesmo servidor dizia `library=cpu`. Na dúvida, confie no log e no `nvidia-smi`.

## Quando der errado

| O que você vê | O que olhar |
|---|---|
| A primeira resposta demora muito e as outras não | Carga do modelo. Aumente o `OLLAMA_KEEP_ALIVE` |
| O modelo ignora o começo do texto | Contexto pequeno. Aumente o `OLLAMA_CONTEXT_LENGTH` |
| Resposta vazia com HTTP 200 | `finish_reason` igual a `length`. Desligue o raciocínio ou aumente o `max_tokens` |
| O processo morre ao carregar | Falta de RAM. Confira com `journalctl -k \| grep -i oom` e use um modelo menor |
| Várias pessoas usando e tudo lento | Por padrão, o Ollama atende uma requisição por vez em cada modelo |

## O que foi testado

As medições são do Ollama 0.40.26 em contêiner, em uma máquina virtual com 4 vCPUs Intel Xeon e 16 GB de RAM, com o Qwen3.5 4B em 4 bits. Esse arquivo só tem a parte de texto, por isso é menor que o da biblioteca. O instalador, o override rodando no systemd e o túnel SSH seguem a documentação e não foram executados nesse ambiente.

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
