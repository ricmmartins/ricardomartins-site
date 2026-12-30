---
slug: "pod-gpu-pending-kubernetes-como-resolver"
title: "Pod com GPU em Pending no Kubernetes: como resolver"
description: "Pod com GPU preso em Pending no Kubernetes ou AKS? Veja o que significam untolerated taint e Insufficient nvidia.com/gpu e como corrigir cada caso."
date: 2026-12-31T08:00:00-05:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - kubernetes
  - aks
  - nvidia
  - troubleshooting
---

Rode `kubectl describe pod` e leia a última linha dos eventos. Se aparecer `untolerated taint`, falta uma toleration no pod. Se aparecer `Insufficient nvidia.com/gpu`, o scheduler não encontrou GPU livre, e isso pode querer dizer que ela está ocupada ou que o Kubernetes nem sabe que ela existe.

`kubectl logs` não ajuda aqui. O container ainda não foi criado.

**tl;dr:** A mensagem do scheduler separa os casos em segundos. O que confunde é `Insufficient nvidia.com/gpu`, porque GPU ocupada e device plugin ausente produzem o mesmo texto.

## O que cada mensagem quer dizer

```bash
kubectl describe pod NOME_DO_POD -n SEU_NAMESPACE
```

| Mensagem no evento | Causa | O que fazer |
|---|---|---|
| `had untolerated taint {sku: gpu}`, ou `had untolerated taint(s)` no Kubernetes 1.35 | O nó está reservado e o pod não tem a toleration | Adicionar a toleration |
| `Insufficient nvidia.com/gpu` | Todas as GPUs ocupadas, ou nenhuma anunciada | Ver a seção abaixo |
| `didn't match Pod's node affinity/selector` | O `nodeSelector` pede um label que o nó não tem | Conferir os labels do nó |
| `pod didn't trigger scale-up` | O autoscaler avaliou e não criou nó | Conferir `maxCount`, quota e tamanho da VM |

As duas primeiras mensagens foram reproduzidas em um Kubernetes 1.34. No 1.35 o scheduler parou de dizer qual taint barrou o pod, e o evento traz só `untolerated taint(s)`. Para saber qual é, olhe o nó com o `kubectl describe node` da próxima seção.

A mensagem soma todos os nós do cluster, então ela pode trazer mais de um motivo. Se o pod não tem `nodeSelector`, um nó de CPU sem taint entra como `Insufficient nvidia.com/gpu`, porque de fato não tem GPU. Antes de procurar GPU livre, confirme se o pod aceita o taint do nó de GPU.

## Falta a toleration

É comum colocar um taint nos nós de GPU para que um pod qualquer não ocupe a máquina mais cara do cluster. A documentação do AKS usa `sku=gpu:NoSchedule` nos exemplos. O pod que precisa da GPU tem que declarar que aceita esse taint:

```yaml
spec:
  tolerations:
    - key: sku
      operator: Equal
      value: gpu
      effect: NoSchedule
  containers:
    - name: treino
      image: SUA_IMAGEM
      resources:
        limits:
          nvidia.com/gpu: 1
```

Confira o taint real antes de copiar, porque cada cluster usa o seu:

```bash
kubectl describe node NOME_DO_NO | grep -A3 Taints
```

A toleration permite que o pod entre no nó, mas não o obriga a ir para lá. Quem leva o pod até a GPU é o pedido de `nvidia.com/gpu`, com um `nodeSelector` se você tiver mais de um tipo de placa.

Remover o taint também destrava o pod. Só que na semana seguinte vai ter um pod de log ocupando o nó de GPU.

## Insufficient nvidia.com/gpu

Primeiro descubra se o nó anuncia alguma GPU:

```bash
kubectl get nodes -o custom-columns='NO:.metadata.name,GPU:.status.allocatable.nvidia\.com/gpu'
```

### Aparece `<none>` ou zero

O hardware pode estar lá, mas o Kubernetes não foi avisado. Quem avisa é o device plugin da NVIDIA. Veja se ele está rodando naquele nó:

```bash
kubectl get pods -A -o wide | grep -i nvidia
```

Uma causa fácil de deixar passar: o nó tem taint e o DaemonSet do device plugin não tem a toleration. O plugin nunca entra no nó, a GPU nunca é anunciada, e o seu pod fica esperando mesmo com tudo certo no YAML dele.

No AKS, isso depende de como o node pool foi criado. Com `--enable-managed-gpu=true`, o AKS instala driver, device plugin e exporter de métricas. Com `--enable-managed-gpu=false`, o device plugin fica [por sua conta](https://learn.microsoft.com/azure/aks/aks-managed-gpu-nodes).

### Aparece 1 ou mais

Então alguém está usando. Liste quem pediu GPU:

```bash
kubectl get pods -A -o custom-columns='NS:.metadata.namespace,POD:.metadata.name,NO:.spec.nodeName,GPU:.spec.containers[*].resources.limits.nvidia\.com/gpu' | grep -v '<none>$'
```

O Kubernetes reserva a GPU inteira pelo que o pod pediu, sem olhar o uso. Um notebook parado desde sexta bloqueia a placa do mesmo jeito que um treino a 100%.

Se o seu pod pede mais GPUs do que um único nó tem, ele também nunca vai caber. Quatro nós com uma GPU cada não atendem um pod que pede quatro.

## O autoscaler não criou outro nó

No AKS, confira o limite do node pool:

```bash
az aks nodepool show --cluster-name SEU_CLUSTER --resource-group SEU_RG \
  --name SEU_NODEPOOL --query '{min:minCount, max:maxCount, atual:count}'
```

Se há espaço até o `maxCount`, olhe a quota da família da VM na região:

```bash
az vm list-usage --location eastus --output table | grep -E 'NC|ND|NV'
```

E veja o que o próprio autoscaler registrou:

```bash
kubectl get events -A --field-selector source=cluster-autoscaler,reason=NotTriggerScaleUp
```

Quota liberada não garante capacidade. Se o erro for de alocação ou de SKU indisponível, pedir mais quota não resolve. Aí o caminho é outra zona, outra região ou outro tamanho de VM.

## Se for um Job, aplicar o YAML de novo não funciona

Você corrige a toleration, roda `kubectl apply` e recebe um erro dizendo que `spec.template` é inválido. O template de um Job não muda depois de criado. Recrie:

```bash
kubectl replace --force -f treino.yaml
```

O comando apaga o Job antigo. Se ele estava em `Pending`, não havia progresso a perder.

## Para não voltar a acontecer

- Deixe a toleration e o pedido de GPU no template que os times copiam.
- Crie um alerta para pod em `Pending` há mais de 10 minutos em namespace de GPU.
- Defina quem pode desligar notebook parado. Sem dono, ninguém desliga.
- Use `ResourceQuota` por namespace para um time não ficar com todas as placas.

Os outros incidentes comuns estão no [playbook de troubleshooting](/troubleshooting-playbook-os-incidentes-que-vao-te-acordar-as-2am/), e o erro de memória tem um post só dele: [CUDA out of memory](/cuda-out-of-memory-como-resolver/).

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
