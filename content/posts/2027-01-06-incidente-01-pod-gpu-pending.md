---
slug: "incidente-01-pod-gpu-pending"
title: "Laboratório: o treino está em Pending e a GPU parece livre"
description: "Laboratório gratuito de infraestrutura de IA: diagnostique um pod com GPU preso em Pending no Kubernetes, no seu computador e sem precisar de GPU."
date: 2027-01-06T08:00:00-05:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - kubernetes
  - laboratorio
  - troubleshooting
---

Este é o incidente 1 de uma série de cinco. Você recebe um cluster quebrado, investiga e corrige. Um script confere o resultado.

Não precisa de GPU nem de conta em nuvem. O laboratório cria um Kubernetes no seu computador e faz um dos nós anunciar uma GPU que não existe. O scheduler se comporta do mesmo jeito, porque ele só conta unidades do recurso.

**Tempo:** 20 a 30 minutos. **Nível:** você já usa `kubectl`.

## O chamado

> **De:** Time de ML
> **Prioridade:** alta
>
> O treino-7b está parado há 20 minutos e preciso do resultado hoje. Nosso nó de GPU está lá, eu vi. Pode olhar?

## Prepare o ambiente

Você precisa de [Docker](https://docs.docker.com/get-docker/), [kind](https://kind.sigs.k8s.io/) e `kubectl`. No Windows, use o WSL.

```bash
mkdir incidente-01 && cd incidente-01
for f in criar.sh ambiente.yaml treino.yaml verificar.sh limpar.sh; do
  curl -fsSLO https://ricardomartins.com.br/labs/incidente-01/$f
done
chmod +x *.sh
./criar.sh
```

Leia os scripts antes de rodar. São curtos, e o hábito é bom. Eles criam um cluster separado chamado `incidente-01` e só mexem nele. O `kind` também muda o contexto atual do `kubectl` para esse cluster.

## Sua missão

Faça o treino terminar, com três condições:

- o nó de GPU continua reservado para quem precisa de GPU;
- o treino continua pedindo GPU;
- você não inventa uma segunda GPU.

Comece por aqui:

```bash
kubectl -n ml-team get pods
```

Quando achar que resolveu:

```bash
./verificar.sh
```

## Pistas

Tente antes de abrir. Elas vão da mais leve para a mais direta.

<details><summary>Pista 1: onde olhar</summary>

O pod não tem log, porque o container nunca existiu. Quem sabe o motivo é o scheduler, e ele escreve nos eventos do pod.

</details>

<details><summary>Pista 2: corrigi e continua em Pending</summary>

Leia o evento de novo. A mensagem mudou? Então o primeiro problema foi resolvido e apareceu outro.

</details>

<details><summary>Pista 3: a GPU está livre mesmo?</summary>

O Kubernetes reserva a GPU pelo que o pod pediu, sem olhar se ela está em uso. Descubra quem pediu.

</details>

## Solução

<details><summary>Abrir a solução completa</summary>

**1. Leia o evento**

```bash
kubectl -n ml-team describe pod -l app=treino-7b
```

```
0/2 nodes are available:
1 node(s) had untolerated taint {node-role.kubernetes.io/control-plane: },
1 node(s) had untolerated taint {sku: gpu}.
```

O nó de GPU recusa pods que não aceitam o taint `sku=gpu`. O outro nó é o control plane e não interessa aqui.

Se o seu `kind` criou um Kubernetes 1.35, a mensagem não diz qual é o taint. Aparece só `2 node(s) had untolerated taint(s)`. Nesse caso, pergunte ao nó:

```bash
kubectl describe node incidente-01-worker | grep -A3 Taints
```

**2. Adicione a toleration**

No `treino.yaml`, logo acima de `containers:`, com o mesmo recuo:

```yaml
      tolerations:
        - key: sku
          operator: Equal
          value: gpu
          effect: NoSchedule
```

O template de um Job não pode ser alterado depois de criado, então `kubectl apply` falha. Recrie:

```bash
kubectl replace --force -f treino.yaml
```

**3. Leia o evento de novo**

```
0/2 nodes are available: 1 Insufficient nvidia.com/gpu, ...
```

O taint do nó de GPU deixou de ser problema, e o que ainda aparece no fim da linha é o do control plane. Agora falta GPU livre.

**4. Descubra quem está com ela**

```bash
kubectl get pods -A -o custom-columns='NS:.metadata.namespace,POD:.metadata.name,GPU:.spec.containers[*].resources.limits.nvidia\.com/gpu' | grep -v '<none>$'
```

O `notebook-ana` está com a única GPU. Antes de desligar o trabalho de alguém, confira de quem é:

```bash
kubectl -n ml-team get deploy notebook-ana -o yaml | head -20
```

A anotação diz que o teste terminou e que pode desligar. Sem ela, o certo seria perguntar.

**5. Libere a GPU**

```bash
kubectl -n ml-team scale deploy notebook-ana --replicas=0
./verificar.sh
```

O treino é agendado sozinho e termina em poucos segundos.

</details>

## O que levar para o trabalho

Foram dois problemas empilhados, e o segundo só apareceu depois que o primeiro foi resolvido. Quando uma correção parece não funcionar, veja se a mensagem mudou antes de desfazer tudo.

Remover o taint também teria destravado a primeira parte. O verificador reprova esse atalho porque ele deixa qualquer pod ocupar a GPU depois.

E a pergunta que sobra não é técnica: quem, no seu time, pode desligar um notebook parado?

Para apagar o ambiente:

```bash
./limpar.sh
```

As outras causas de `Pending`, incluindo quota e autoscaler no AKS, estão em [pod com GPU em Pending no Kubernetes](/pod-gpu-pending-kubernetes-como-resolver/).

*Este laboratório faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*

*O cenário é fictício, mas o tipo de problema é real.*
