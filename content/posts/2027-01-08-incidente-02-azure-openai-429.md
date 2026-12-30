---
slug: "incidente-02-azure-openai-429"
title: "Laboratório: 90 pedidos, 600 requisições e um monte de 429"
description: "Laboratório gratuito de infraestrutura de IA: descubra por que uma aplicação recebe erro 429 do Azure OpenAI e corrija sem aumentar a cota. Só precisa de Python."
date: 2027-01-08T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - azure
  - azure-openai
  - laboratorio
  - troubleshooting
---

Este é o incidente 2 de uma série de cinco. Você recebe uma aplicação quebrada, investiga e corrige. Um script confere o resultado.

Só precisa de Python 3. Não usa GPU, Docker nem conta em nuvem. Uma API simulada roda no seu computador e recusa requisições de um jeito parecido com o de um deployment do Azure OpenAI.

**Tempo:** 20 a 30 minutos. **Nível:** você lê e altera um script Python curto.

## O chamado

> **De:** Time de produto
> **Prioridade:** alta
>
> O chat fica lento e às vezes dá erro quando o resumo dos documentos começa. O log está cheio de 429. Já pedi aumento de cota, mas ainda não saiu. Dá para resolver antes?

## Prepare o ambiente

```bash
mkdir incidente-02 && cd incidente-02
for f in servidor.py cliente.py app.py verificar.py; do
  curl -fsSLO https://ricardomartins.com.br/labs/incidente-02/$f
done
python3 app.py
```

Leia os scripts antes de rodar. O servidor só escuta em `127.0.0.1` e termina junto com o programa.

| Arquivo | O que é |
|---|---|
| `app.py` | A aplicação com problema. É o único que você altera |
| `cliente.py` | Imita as repetições automáticas do SDK da OpenAI |
| `servidor.py` | A API simulada, com limite de 300 requisições por minuto (RPM) |
| `verificar.py` | Confere a sua correção |

Depois de uns 30 segundos aparece um resumo. O começo dele é parecido com este:

```
 seg   aceitas  429
   2       1       0
   3       5      56  ########################################################
   4       5      52  ####################################################
   5       5      94  ############################################################
```

No fim vêm os totais. A aplicação tinha 90 pedidos para fazer e enviou mais de 600 requisições. Os números mudam um pouco a cada execução.

## Sua missão

Atenda as 30 perguntas do chat e os 60 documentos, com estas condições:

- o limite do serviço continua o mesmo;
- nenhum documento fica de fora;
- nenhum usuário do chat espera mais de 5 segundos;
- o total fica em até 150 requisições;
- se o serviço cair, cada pedido tenta de novo poucas vezes e desiste.

Quando achar que resolveu:

```bash
python3 verificar.py
```

## Pistas

Tente antes de abrir. Elas vão da mais leve para a mais direta.

<details><summary>Pista 1: 90 pedidos cabem em 300 por minuto</summary>

Cabem na média. Só que o limite não espera o minuto acabar para fazer a conta. Olhe quantas requisições chegam no segundo 3.

</details>

<details><summary>Pista 2: de onde vêm as outras 500</summary>

Procure quem repete uma chamada que falhou. Tem mais de um lugar.

</details>

<details><summary>Pista 3: corrigi as repetições e o lote ainda falha</summary>

Sessenta documentos saem no mesmo instante e o serviço aceita 5 por segundo. Alguém precisa esperar, e o chat não pode ser.

</details>

## Solução

<details><summary>Abrir a solução completa</summary>

**1. Conte as tentativas de um pedido**

O `cliente.py` faz 1 chamada e repete até 2 vezes. São 3 requisições. A função `chamar`, no `app.py`, repete isso 5 vezes. Um pedido pode virar 15 requisições.

E a requisição recusada também conta no limite. Quanto mais a aplicação insiste, menos espaço sobra.

**2. Deixe só uma camada repetindo**

O cliente já espera o tempo que o servidor pede em `retry-after-ms`. Fique com ele e tire o laço da aplicação:

```python
def criar_cliente(base_url):
    return Cliente(base_url, max_retries=5)


def chamar(cliente, texto, origem, ident):
    """Devolve True se conseguiu resposta."""
    try:
        cliente.perguntar(texto, origem=origem, ident=ident)
        return True
    except RateLimitError:
        return False
```

Rode o verificador. O total cai para perto de 330, mas o lote ainda perde documentos.

**3. Dê um ritmo ao lote**

O serviço aceita 5 requisições por segundo e o chat usa 1. Sobram 4 para o lote, no máximo. Com uma a cada 0,4 segundo, ele usa 2,5 e deixa folga:

```python
def rodar_lote(cliente, resultados):
    """Resume todos os documentos."""
    threads = []
    for n in range(DOCUMENTOS):
        t = threading.Thread(target=lambda n=n: resultados.__setitem__(
            n, chamar(cliente, f"Resuma o documento {n}", "lote", n)))
        t.start()
        threads.append(t)
        time.sleep(0.4)
    for t in threads:
        t.join()
```

**4. Confira**

```bash
python3 verificar.py
```

O total fica perto de 112. Ainda aparecem alguns 429 entre os segundos 14 e 20, porque a API simulada reduz o limite de propósito nesse trecho. As repetições absorvem isso e ninguém fica sem resposta.

</details>

## O que levar para o trabalho

**O limite por minuto é cobrado em janelas menores.** A Microsoft diz que o Azure OpenAI avalia as requisições em períodos de [1 ou 10 segundos, normalmente](https://learn.microsoft.com/azure/foundry/openai/how-to/quota). Uma rajada pode levar 429 mesmo com a média do minuto dentro do limite.

**Escolha uma camada para repetir.** O SDK da OpenAI para Python já tenta de novo 2 vezes por padrão. Se você usa `tenacity` ou um laço próprio, passe `max_retries=0` no cliente. Se não usa, ajuste o `max_retries` e pare por aí.

**Trabalho em lote não disputa com usuário.** Espaçar as chamadas resolve aqui. Em produção, um deployment separado para o lote ou uma fila com ritmo controlado dão mais segurança.

**Mais cota ajuda quando a demanda real passa do limite.** Neste caso ela cabia. Conte os pedidos e as requisições antes de abrir o chamado.

O laboratório simplifica duas coisas. Ele só limita requisições, e o serviço real também limita tokens por minuto (TPM). E com vários clientes repetindo ao mesmo tempo, some um atraso aleatório à espera, o jitter, para que eles não voltem todos juntos.

Para apagar tudo, remova a pasta `incidente-02`.

O diagnóstico em um deployment de verdade está no [playbook de troubleshooting](/troubleshooting-playbook-os-incidentes-que-vao-te-acordar-as-2am/). Para limites, regiões e PTU, veja [Azure OpenAI em produção](/azure-openai-em-producao-tokens-throughput-e-alta-disponibilidade/). O laboratório anterior é o [pod com GPU em Pending](/incidente-01-pod-gpu-pending/).

*Este laboratório faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*

*O cenário é fictício, mas o tipo de problema é real.*
