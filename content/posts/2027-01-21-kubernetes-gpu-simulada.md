---
slug: "kubernetes-gpu-simulada"
title: "Como testar Kubernetes com GPU sem ter uma GPU"
description: "Monte um cluster Kubernetes no seu computador com 4 GPUs simuladas e teste agendamento, taint e cota por time. Com kind, em 10 minutos."
date: 2027-01-21T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - kubernetes
  - laboratorio
---

O agendador do Kubernetes não sabe o que é uma GPU. Ele só vê um número: este nó tem 4 unidades de `nvidia.com/gpu`, este pod pede 3. Se você escrever esse número em um nó comum, todo o agendamento passa a funcionar como em um cluster com placa de verdade.

Isso basta para testar YAML, taint, cota e o comportamento de um pod que não cabe, sem pagar uma VM com GPU ligada. O que não dá para testar está [no fim](#o-que-não-dá-para-testar).

## O que você precisa

[Docker](https://docs.docker.com/get-docker/), [kind](https://kind.sigs.k8s.io/) e `kubectl`. No Windows, use o WSL.

## 1. Crie o cluster

Salve como `cluster.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
name: gpu-lab
nodes:
  - role: control-plane
  - role: worker
    labels: { gpu: a10 }
  - role: worker
```

```bash
kind create cluster --config cluster.yaml
```

São três nós. O primeiro worker vai fazer o papel do nó de GPU, e o segundo é um nó comum.

## 2. Adicione 4 GPUs que não existem

```bash
kubectl patch node gpu-lab-worker --subresource=status --type=merge \
  -p '{"status":{"capacity":{"nvidia.com/gpu":"4"},"allocatable":{"nvidia.com/gpu":"4"}}}'
```

Confira:

```bash
kubectl get nodes -o custom-columns='NO:.metadata.name,GPU:.status.allocatable.nvidia\.com/gpu'
```

```
NO                      GPU
gpu-lab-control-plane   <none>
gpu-lab-worker          4
gpu-lab-worker2         <none>
```

Em um nó real, quem escreve esse número é o device plugin da NVIDIA. Aqui é você. O Kubernetes chama isso de [recurso estendido](https://kubernetes.io/docs/tasks/administer-cluster/extended-resource-node/).

## 3. Reserve o nó para quem precisa de GPU

```bash
kubectl taint node gpu-lab-worker sku=gpu:NoSchedule
```

Sem o taint, qualquer pod comum pode ocupar a CPU e a memória do nó mais caro do cluster.

## 4. Rode um pod que pede 3 GPUs

Salve como `treino.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: treino
spec:
  restartPolicy: Never
  tolerations:
    - { key: sku, operator: Equal, value: gpu, effect: NoSchedule }
  containers:
    - name: treino
      image: busybox:1.36
      command: [sh, -c, "echo treinando; sleep 3600"]
      resources:
        limits: { nvidia.com/gpu: 3 }
```

```bash
kubectl create namespace ml
kubectl -n ml apply -f treino.yaml
kubectl -n ml get pods -o wide
```

Ele vai para o `gpu-lab-worker`, o único que tem GPU.

## 5. Peça mais do que cabe

Crie um segundo pod igual:

```bash
sed 's/name: treino$/name: treino-2/' treino.yaml | kubectl -n ml apply -f -
kubectl -n ml describe pod treino-2 | tail -3
```

```
0/3 nodes are available: 1 node(s) had untolerated taint
{node-role.kubernetes.io/control-plane: }, 2 Insufficient nvidia.com/gpu.
```

Sobrou 1 GPU e o pod pede 3, então ele fica em `Pending`. É a mesma mensagem de um cluster real. Quem reservou o quê aparece aqui:

```bash
kubectl describe node gpu-lab-worker | grep -A9 'Allocated resources'
```

O `treino` só executa um `sleep`, e as 3 GPUs estão ocupadas do mesmo jeito. O Kubernetes conta reserva, e não uso.

## 6. Limite as GPUs de um time

```bash
kubectl create namespace pesquisa
kubectl -n pesquisa create quota gpu --hard=requests.nvidia.com/gpu=2
kubectl -n pesquisa apply -f treino.yaml
```

```
pods "treino" is forbidden: exceeded quota: gpu,
requested: requests.nvidia.com/gpu=3, used: requests.nvidia.com/gpu=0,
limited: requests.nvidia.com/gpu=2
```

Repare na diferença. Falta de GPU deixa o pod em `Pending`. Cota estourada recusa o pod na hora. Quando o pod vem de um Job ou Deployment, o erro de cota aparece nos eventos do Job ou do ReplicaSet, e nenhum pod é criado. É por isso que muita gente procura no lugar errado.

## Onde isso é útil

- **Revisar YAML antes de subir.** Toleration esquecida e nome de recurso errado aparecem em segundos.
- **Testar em CI.** O cluster sobe em um runner comum, e você confere se os manifestos agendam.
- **Treinar o time.** Dá para provocar `Pending`, cota estourada e nó cheio sem afetar ninguém.

## O que não dá para testar

- **Nada que use a placa.** Não há driver, CUDA nem `nvidia-smi` dentro do pod.
- **Métricas de GPU.** O dcgm-exporter precisa de uma placa de verdade.
- **Dividir uma GPU**, com MIG ou time-slicing. Isso é trabalho do device plugin.
- **Desempenho.** Nenhuma conclusão sobre velocidade sai daqui.

O número continua no nó se ele reiniciar, mas some quando você apaga o cluster.

Para limpar:

```bash
kind delete cluster --name gpu-lab
```

Agora que o ambiente funciona, tente resolver um problema nele: o [laboratório do pod em Pending](/incidente-01-pod-gpu-pending/) usa a mesma técnica e tem um verificador. As causas em um cluster real, incluindo quota e autoscaler do AKS, estão em [pod com GPU em Pending](/pod-gpu-pending-kubernetes-como-resolver/).

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
