---
slug: "incidente-04-cuda-out-of-memory"
title: "Laboratório: o modelo cabe na GPU, mas o servidor cai"
description: "Laboratório gratuito de infraestrutura de IA: descubra por que um servidor de LLM cai com CUDA out of memory e corrija sem trocar de GPU. Só precisa de Python."
date: 2027-01-12T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - cuda
  - llm
  - laboratorio
  - troubleshooting
---

Este é o incidente 4 de uma série de cinco. Você recebe um servidor quebrado, investiga e corrige. Um script confere o resultado.

Só precisa de Python 3. A GPU é simulada: um programa conta a memória de um modelo de 8B em uma placa de 24 GiB, sem calcular nada. A conta de memória é a mesma de um modelo real desse tamanho.

**Tempo:** 30 minutos. **Nível:** você lê e altera uma classe Python curta.

## O chamado

> **De:** Time de plataforma
> **Prioridade:** alta
>
> O servidor do modelo sobe bem e cai todo dia com CUDA out of memory. Reiniciamos e ele volta. O modelo ocupa 15 GiB e a placa tem 24, então sobra memória. Precisamos de uma GPU maior?

## Prepare o ambiente

```bash
mkdir incidente-04 && cd incidente-04
for f in gpu.py trafego.py servidor.py verificar.py; do
  curl -fsSLO https://ricardomartins.com.br/labs/incidente-04/$f
done
python3 servidor.py
```

| Arquivo | O que é |
|---|---|
| `servidor.py` | O servidor com problema. É o único que você altera |
| `gpu.py` | A GPU simulada e o KV cache |
| `trafego.py` | 160 pedidos: prompts curtos de manhã, documentos inteiros à tarde |
| `verificar.py` | Confere a sua correção |

O resumo mostra a memória subindo até o erro:

```
 passo   na fila  gerando  prontos  memória
     0         0        0        0  16.0 GiB ################
  1000        12       10       11  18.9 GiB ###################
  2000        26       10       28  21.8 GiB ######################
  2500        34       10       36  23.3 GiB #######################

 torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 167.38 MiB. ...
```

## Sua missão

Atenda os 160 pedidos, com estas condições:

- a GPU continua com 24 GiB;
- nenhum prompt é cortado;
- ninguém espera mais de 9.000 passos na fila;
- a memória volta ao ponto inicial quando tudo termina.

Um passo é o tempo de gerar um token para cada pedido em andamento. Quando achar que resolveu:

```bash
python3 verificar.py
```

## Pistas

Tente antes de abrir. Elas vão da mais leve para a mais direta.

<details><summary>Pista 1: 10 gerando, e a memória sobe</summary>

O número de pedidos em andamento não passa de 10, mas a memória só cresce. O que acontece com o cache de quem já terminou?

</details>

<details><summary>Pista 2: agora ele cai à tarde</summary>

Dez pedidos de 500 tokens e dez de 14 mil não ocupam a mesma memória. O servidor conta pedidos. O que ele deveria contar?

</details>

<details><summary>Pista 3: contei os tokens do prompt e ainda cai</summary>

O cache cresce enquanto a resposta é gerada. Quem já entrou ainda vai ocupar mais memória do que ocupa agora.

</details>

## Solução

<details><summary>Abrir a solução completa</summary>

**1. Libere o cache de quem terminou**

O `terminar` tira o pedido da lista de ativos, mas o cache fica reservado. É um vazamento:

```python
    def terminar(self, req):
        del self.ativos[req.id]
        self.caches.pop(req.id).liberar()
```

Rode de novo. O servidor passa da manhã e cai à tarde, por volta do passo 5.000.

**2. Faça a conta do que cabe**

Cada token ocupa 131.072 bytes no KV cache, ou 128 KiB. Um pedido de 14 mil tokens ocupa cerca de 1,7 GiB. Dez deles pedem 17 GiB, e sobram 8 depois dos pesos e do runtime.

Diminuir o limite de 10 para 5 evita a queda, mas a fila cresce demais: os pedidos pequenos esperam por uma vaga que caberia.

**3. Controle a entrada pela memória**

Reserve o máximo que cada pedido pode ocupar, com o prompt e a resposta. Desconte também o que os pedidos em andamento ainda vão crescer:

```python
    def pode_entrar(self, req):
        """O próximo pedido da fila pode começar agora?"""
        ainda_vai_crescer = sum(
            r.prompt + r.max_saida - self.caches[r.id].tokens
            for r in self.ativos.values())
        tokens = ainda_vai_crescer + req.prompt + req.max_saida
        return tokens * BYTES_POR_TOKEN <= self.gpu.livre()
```

**4. Confira**

```bash
python3 verificar.py
```

Os 160 pedidos terminam com pico de 23,5 GiB. A mesma GPU dá conta.

</details>

## O que levar para o trabalho

**O modelo caber não quer dizer que o tráfego cabe.** Os pesos são fixos. O KV cache cresce com o número de conversas e com o tamanho delas. A conta completa está em [quanta VRAM para rodar um LLM](/quanta-vram-para-rodar-llm/).

**Veja a forma do gráfico.** Memória que só sobe, com carga estável, sugere vazamento. Memória que salta junto com um tipo de pedido sugere falta de controle na entrada. Aqui eram os dois.

**Limite tokens, e não só pedidos.** Um limite de concorrência trata um prompt de 300 tokens igual a um de 14 mil.

**Um motor pronto já cuida de boa parte disso.** O vLLM reserva o espaço do KV cache ao subir. Quando esse espaço acaba, ele [interrompe pedidos e recalcula depois](https://docs.vllm.ai/en/v0.11.0/configuration/optimization.html), em vez de cair. Isso evita a queda, mas aparece como latência.

O laboratório simplifica bastante. Um servidor real também tem fragmentação e memória temporária de cálculo, então deixe uma folga maior que a daqui.

Para apagar tudo, remova a pasta `incidente-04`.

Se o erro acontece no treino, veja [CUDA out of memory: como resolver](/cuda-out-of-memory-como-resolver/). O laboratório anterior é o [driver de GPU quebrado](/incidente-03-driver-gpu-quebrado/).

*Este laboratório faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*

*O cenário é fictício, mas o tipo de problema é real.*
