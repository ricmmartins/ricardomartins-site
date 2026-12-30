---
slug: "incidente-05-latencia-p99-llm"
title: "Laboratório: a média está ótima e os usuários reclamam"
description: "Laboratório gratuito de infraestrutura de IA: descubra o que causa a latência P99 alta em um servidor de LLM e corrija o escalonador. Só precisa de Python."
date: 2027-01-14T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - llm
  - vllm
  - laboratorio
  - troubleshooting
---

Este é o incidente 5, o último da série. Você recebe um servidor lento, investiga e corrige. Um script confere o resultado.

Só precisa de Python 3. O motor de inferência é simulado, com custos de tempo inventados. O mecanismo é o mesmo dos motores reais: prompts e respostas dividem os passos da GPU.

**Tempo:** 30 a 40 minutos. **Nível:** você lê e altera uma função Python curta.

## O chamado

> **De:** Suporte
> **Prioridade:** alta
>
> Vários usuários dizem que o chat congela no meio da resposta e às vezes demora para começar. O painel mostra média de 157 ms até o primeiro token, tudo verde. Quem está certo?

## Prepare o ambiente

```bash
mkdir incidente-05 && cd incidente-05
for f in motor.py escalonador.py verificar.py; do
  curl -fsSLO https://ricardomartins.com.br/labs/incidente-05/$f
done
python3 escalonador.py
```

| Arquivo | O que é |
|---|---|
| `escalonador.py` | Decide o trabalho de cada passo. É o único que você altera |
| `motor.py` | O motor simulado e o tráfego de 1.200 pedidos |
| `verificar.py` | Confere a sua correção |

O resumo mostra os dois lados da história:

```
                                      média     P50     P99
 até o primeiro token (ms)              157      92    1943
 maior pausa na resposta (ms)           190     106    1938
```

Metade dos usuários espera até 92 ms. Um em cada cem espera quase 2 segundos ou mais.

## Sua missão

Chegue a estes números, sem recusar nenhum pedido:

- P99 da maior pausa na resposta em até 150 ms;
- P99 até o primeiro token em até 1.000 ms;
- nenhum prompt longo espera mais de 6 segundos.

Quando achar que resolveu:

```bash
python3 verificar.py
```

## Pistas

Tente antes de abrir. Elas vão da mais leve para a mais direta.

<details><summary>Pista 1: quem está no tráfego</summary>

Abra o `motor.py` e veja `criar_pedidos`. Quase todos os prompts têm até 800 tokens. Alguns são bem diferentes. Quanto tempo leva um passo com um deles?

</details>

<details><summary>Pista 2: o passo é compartilhado</summary>

Quem está gerando resposta só recebe o próximo token quando o passo termina. Um prompt não precisa ser processado inteiro em um passo só.

</details>

<details><summary>Pista 3: as pausas sumiram, mas o começo ainda demora</summary>

Se o prompt longo usa todo o orçamento de cada passo, quem chega depois espera ele acabar. Dá para os dois avançarem no mesmo passo?

</details>

## Solução

<details><summary>Abrir a solução completa</summary>

**1. Ache o que os casos lentos têm em comum**

Um em cada 150 pedidos traz um prompt de 16 mil tokens. No motor simulado, cada token de prompt custa 0,12 ms. Um passo com esse prompt leva perto de 2 segundos, e todo mundo que está no passo espera junto.

São só 8 pedidos em 1.200, mas cada um trava as respostas de vários outros.

**2. Divida o prompt em pedaços**

Dê a cada passo um orçamento de 512 tokens de prompt. O que não couber fica para o próximo:

```
orçamento = 512
para cada pedido, do mais antigo para o mais novo:
    processa o que couber no orçamento
```

A pausa P99 cai de 1.938 para 81 ms. O tempo até o primeiro token piora: 2.382 ms. O prompt longo agora ocupa o orçamento inteiro por mais de 30 passos, e os curtos esperam atrás dele.

**3. Limite quanto um pedido usa por passo**

Com no máximo 256 tokens por pedido, sempre sobra espaço para outro avançar:

```python
def montar_passo(fila, ativos):
    orcamento = 512
    por_pedido = 256

    pendentes = [r for r in ativos if r.falta_prompt]
    vagas = MAX_ATIVOS - len(ativos)
    trabalho = []
    for req in pendentes + list(fila[:vagas]):
        if orcamento == 0:
            break
        tokens = min(req.falta_prompt, por_pedido, orcamento)
        trabalho.append((req, tokens))
        orcamento -= tokens
    return trabalho
```

**4. Confira**

```bash
python3 verificar.py
```

A pausa P99 fica em 81 ms e o P99 até o primeiro token em 816 ms. O preço aparece nos prompts longos: o pior caso passa de 2 para 3,9 segundos. Alguém paga a conta, e aqui é quem mandou 16 mil tokens.

Atender primeiro os prompts com menos tokens pendentes também funciona. Nesse caso, cuide para que um prompt longo não fique esperando para sempre.

</details>

## O que levar para o trabalho

**A média escondeu o problema.** Acompanhe P50 e P99 separados, e meça duas coisas: o tempo até o primeiro token (TTFT) e o intervalo entre tokens (ITL). O congelamento no meio da resposta não aparece no TTFT.

**Procure o que os lentos têm em comum.** Separe a latência por tamanho de prompt antes de pensar em mais GPU. Uma segunda GPU diluiria o problema, e o prompt longo continuaria travando quem estivesse com ele.

**No vLLM, isso é configuração.** O [chunked prefill já vem ligado](https://docs.vllm.ai/en/v0.11.0/configuration/optimization.html) na versão atual. O `--max-num-batched-tokens` é o orçamento do passo: valores menores reduzem as pausas, e maiores aceleram o primeiro token. O `--long-prefill-token-threshold` limita quanto um prompt longo usa por passo e vem [desligado por padrão](https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/config/scheduler.py).

Os valores 512 e 256 servem para este motor simulado. No seu servidor, meça com o seu tráfego.

Para apagar tudo, remova a pasta `incidente-05`.

## A série completa

1. [Pod com GPU preso em Pending](/incidente-01-pod-gpu-pending/)
2. [429 do Azure OpenAI](/incidente-02-azure-openai-429/)
3. [Driver de GPU quebrado](/incidente-03-driver-gpu-quebrado/)
4. [CUDA out of memory](/incidente-04-cuda-out-of-memory/)
5. Latência P99, este aqui

*Este laboratório faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*

*O cenário é fictício, mas o tipo de problema é real.*
