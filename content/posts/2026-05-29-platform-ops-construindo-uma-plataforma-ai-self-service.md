---
slug: "platform-ops-construindo-uma-plataforma-ai-self-service"
translationKey: "platform-ops-building-a-self-service-ai-platform"
aliases:
  - "/posts/platform-ops-construindo-uma-plataforma-ai-self-service/"
title: "Platform ops: construindo uma plataforma de IA self-service"
description: "Você virou o gargalo. Multi-tenancy, GPU scheduling, Kueue, quotas, priority classes e como parar de ser help desk e virar platform engineer."
date: 2026-05-29T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - azure
  - platform-engineering
  - kubernetes
  - kueue
  - multi-tenancy
  - gpu-scheduling
series:
  - "AI para Engenheiros de Infraestrutura"
---

Décimo post da série. No [anterior](/cost-engineering-para-ai-quando-gpu-idle-custa-mais-que-seu-carro/), controlamos custos com Spot VMs, right-sizing e FinOps. Agora: como parar de ser um help desk humano pra GPU.

**tl;dr:** Quando cada time começa a pedir GPU por DM, já passou da hora de virar plataforma. Namespaces, quotas, filas e prioridades resolvem isso.

## O canal do Slack que comeu sua agenda

Seis meses atrás, você provisionou uma VM GPU pro time de ML. Configurou drivers, montou storage, fechou o ticket. Pareceu mais um request normal de infraestrutura.

Hoje, você tem quatro times, três clusters AKS, dezenas de GPU node pools e uma coleção crescente de endpoints Azure OpenAI. Cada time quer seus recursos, suas quotas e seus SLAs. Seus DMs viraram help desk: "Dá pra dar mais GPUs?" "Por que meu training job está Pending?" "Quem tá usando todas as A100s?"

Esse é o ponto de inflexão. Você saiu de "suportar projetos de IA" pra "ser o gargalo de uma plataforma de IA". Trabalhar mais horas não resolve. O que resolve é montar os sistemas, políticas e automação que deixam os times se auto-servirem sem você perder o controle.

## De projeto de IA pra plataforma de IA

Platform engineering não é novo. Você já faz isso há anos com web apps, bancos de dados e CI/CD. A ideia é infraestrutura reutilizável e self-service que os times consomem sem abrir ticket. Golden paths e workflows opinados, do código à produção.

Infra de IA segue o mesmo princípio. Em vez de provisionar GPU VMs ad hoc, você constrói templates. Em vez de criar namespaces manualmente, oferece portal self-service. Em vez de responder "como faço deploy de modelo?", oferece um pipeline que faz.

**Tradução infra ↔ IA:** Platform engineering é a mesma disciplina que você já conhece, agora aplicada a GPU compute, model registries e inference endpoints em vez de web apps e SQL databases. As camadas de abstração mudam; o raciocínio não.

## O que automatizar vs. o que controlar

| Categoria | Self-service | Requer aprovação |
|-----------|:---:|:---:|
| Namespaces dev/test | ✅ | |
| GPU alocações pequenas (1-2 GPUs) | ✅ | |
| Endpoints de inference em produção | | ✅ |
| Training jobs grandes (8+ GPUs) | | ✅ |
| Provisionamento de novo cluster | | ✅ |
| Ambientes Jupyter notebook | ✅ | |
| Criação de endpoint Azure OpenAI | | ✅ |
| Volumes de storage pra datasets | ✅ | |

**Regra:** Se um erro custa menos que centenas de dólares e pode ser revertido em minutos, faça self-service. Se envolve recursos caros, tráfego de produção ou impacto cross-team, coloque um gate.

## Multi-tenancy: isolamento vs. eficiência

| Nível de isolamento | Eficiência de custo | Boundary de segurança | Overhead operacional | Melhor pra |
|--------------------|--------------------|----------------------|---------------------|------------|
| **Namespace** | ⭐⭐⭐⭐⭐ | Baixo | Baixo | Times trusted compartilhando cluster |
| **Node pool** | ⭐⭐⭐⭐ | Médio | Médio | Times precisando GPU types dedicados |
| **Cluster** | ⭐⭐⭐ | Alto | Alto | Times com compliance requirements diferentes |
| **Subscription** | ⭐⭐ | Muito alto | Muito alto | Workloads regulados, billing separado |

A maioria das organizações cai num híbrido: um ou dois clusters compartilhados com namespaces por time e node pools GPU dedicados, mais clusters separados pra inference em produção e workloads regulados.

### RBAC scoping por namespace

```yaml
# team-data-science-role.yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: team-data-science
  name: gpu-workload-role
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps", "persistentvolumeclaims"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: [""]
    resources: ["pods/log", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["batch"]
    resources: ["jobs"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: ["batch.volcano.sh"]
    resources: ["jobs"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: ["kueue.x-k8s.io"]
    resources: ["localqueues", "workloads"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  namespace: team-data-science
  name: gpu-workload-binding
subjects:
  - kind: Group
    name: <entra-group-object-id>
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: gpu-workload-role
  apiGroup: rbac.authorization.k8s.io
```

O binding aponta pro object ID do grupo do time no Entra ID, o que exige um cluster com [integração com o Entra](https://learn.microsoft.com/azure/aks/kubernetes-rbac-entra-id). Eles deployam workloads no namespace deles, mas não tocam em recursos de outros times nem em objetos cluster-level. O `patch` está ali porque o `kubectl apply` precisa dele pra alterar algo que já existe, e o `pods/log` porque sem ele todo job que falha volta pra você como ticket.

RBAC controla quais objetos o time cria, e não o que vai dentro deles. Quem pode criar pod pode pedir um container privilegiado ou montar um diretório do nó, e sair do namespace por ali. Feche essa porta com Pod Security Admission, colocando no namespace o label `pod-security.kubernetes.io/enforce: baseline`. Os containers continuam dividindo o kernel do nó, e por isso a tabela marca o isolamento por namespace como baixo.

### Resource quotas (sem isso, um time come todas as GPUs)

```yaml
# team-data-science-quota.yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  namespace: team-data-science
  name: gpu-quota
spec:
  hard:
    requests.cpu: "64"
    requests.memory: 256Gi
    requests.nvidia.com/gpu: "8"
    limits.cpu: "128"
    limits.memory: 512Gi
    pods: "50"
```

Isso limita o time a 8 GPUs, 64 CPU cores e 256 GiB de memória. Podem distribuir entre pods como quiserem, um job com 8 GPUs ou oito jobs com 1 GPU cada, mas não passam do total. Pra recursos estendidos como GPU, a quota só funciona com o [prefixo `requests.`](https://kubernetes.io/docs/concepts/policy/resource-quotas/). A API aceita `limits.nvidia.com/gpu` sem reclamar, mas ele não bloqueia nada.

Tem um efeito colateral. Quando a quota cobre CPU e memória, todo pod que não declara esses valores é rejeitado. Um `LimitRange` preenche os padrões:

```yaml
# team-data-science-limitrange.yaml
apiVersion: v1
kind: LimitRange
metadata:
  namespace: team-data-science
  name: container-defaults
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "1"
        memory: 4Gi
      default:
        cpu: "2"
        memory: 8Gi
```

> **Cuidado:** ResourceQuota atua na admissão, não no scheduler. Um Deployment ou Job acima da quota é criado normalmente, e o erro aparece nos eventos dele na hora de criar os pods. Se você abaixar uma quota abaixo do uso atual, os pods existentes continuam rodando. Os próximos creates é que passam a falhar. Planeje mudanças de quota em maintenance windows.

### Network isolation entre namespaces

```yaml
# deny-cross-namespace.yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  namespace: team-data-science
  name: deny-other-namespaces
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector: {}
```

Pods dentro do namespace conversam entre si; tráfego de entrada vindo de outros namespaces é bloqueado. Se você quer isolamento completo entre namespaces, adicione também políticas de Egress ou aplique a mesma regra de Ingress nos outros namespaces. Se for restringir Egress, libere o DNS (porta 53 pro `kube-dns` no `kube-system`), senão os pods não resolvem nome nenhum. Adicione regras explícitas pra serviços compartilhados (model registries, monitoring).

No AKS, NetworkPolicy só funciona se o cluster tiver um [mecanismo de política](https://learn.microsoft.com/azure/aks/use-network-policies), como o Cilium. Sem ele, o objeto é criado e nada é bloqueado. Teste com um `curl` entre dois namespaces.

## GPU scheduling e filas

### O problema de sempre

GPU é finito e caro. Um nó Standard_NC24ads_A100_v4 custa algo perto de $3,67 por hora em pay-as-you-go Linux no East US, em dezembro de 2026. O de quatro GPUs, Standard_NC96ads_A100_v4, fica em torno de $14,69. Com 20 nós e 4 times, scheduling first-come-first-served vira atrito constante. Training monopoliza GPU por horas. Inference fica sem espaço. Data scientist manda 10 jobs de uma vez e depois pergunta por que só 2 rodam.

### Priority classes

```yaml
# priority-classes.yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: production-inference
value: 1000000
globalDefault: false
preemptionPolicy: PreemptLowerPriority
description: "Inference de produção. Nunca sofre preemption de training."
---
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: scheduled-training
value: 100000
globalDefault: false
preemptionPolicy: PreemptLowerPriority
description: "Training jobs com deadline."
---
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: exploratory
value: 1000
globalDefault: true
preemptionPolicy: Never
description: "Notebooks e experimentos. Podem sofrer preemption."
```

Com essa hierarquia: inference em produção preempta training se GPUs estão escassas. Training preempta notebooks exploratórios. Mas exploratórios nunca preemptam nada; esperam na fila.

Preemption mata o pod. Um treino sem checkpoint perde tudo desde o começo, então faça do checkpoint um requisito pra classe `scheduled-training`. E `globalDefault: true` vale pra todo pod novo do cluster sem classe, inclusive os que não têm nada a ver com IA.

Por padrão, qualquer time pode colocar `production-inference` no próprio pod e furar a fila. Bloqueie com uma quota no namespace de cada time:

```yaml
# priority-guard.yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  namespace: team-data-science
  name: no-production-priority
spec:
  hard:
    pods: "0"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values: ["production-inference"]
```

> **Dica:** Use `preemptionPolicy: Never` pra workloads exploratórios. Previne stampede onde 50 pods de notebook tentam preemptar uns aos outros.

### Kueue: fair scheduling pra batch de IA

Kubernetes nativo não entende job queuing. Se você submete 100 jobs e tem capacidade pra 10, Kubernetes cria 100 pods pendentes. Kueue adiciona uma camada de fila que mantém cada job suspenso até haver quota pra ele.

```yaml
# resource-flavors.yaml
apiVersion: kueue.x-k8s.io/v1beta2
kind: ResourceFlavor
metadata:
  name: a100-spot
spec:
  nodeLabels:
    kubernetes.azure.com/scalesetpriority: spot
  tolerations:
    - key: kubernetes.azure.com/scalesetpriority
      operator: Equal
      value: spot
      effect: NoSchedule
---
apiVersion: kueue.x-k8s.io/v1beta2
kind: ResourceFlavor
metadata:
  name: a100-ondemand
spec:
  nodeLabels:
    gpu-tier: a100-ondemand   # az aks nodepool add --labels gpu-tier=a100-ondemand
---
# cluster-queue.yaml
apiVersion: kueue.x-k8s.io/v1beta2
kind: ClusterQueue
metadata:
  name: gpu-cluster-queue
spec:
  namespaceSelector: {}
  resourceGroups:
    - coveredResources: ["cpu", "memory", "nvidia.com/gpu"]
      flavors:
        - name: a100-spot
          resources:
            - name: "cpu"
              nominalQuota: 128
            - name: "memory"
              nominalQuota: 512Gi
            - name: "nvidia.com/gpu"
              nominalQuota: 16
        - name: a100-ondemand
          resources:
            - name: "cpu"
              nominalQuota: 64
            - name: "memory"
              nominalQuota: 256Gi
            - name: "nvidia.com/gpu"
              nominalQuota: 8
  preemption:
    withinClusterQueue: LowerPriority
---
# local-queue.yaml
apiVersion: kueue.x-k8s.io/v1beta2
kind: LocalQueue
metadata:
  namespace: team-nlp
  name: team-nlp-queue
spec:
  clusterQueue: gpu-cluster-queue
```

Times submetem jobs pra sua LocalQueue e o ClusterQueue enforça a capacidade global. Os ResourceFlavor ligam cada quota aos nós certos; sem eles, o ClusterQueue fica inativo. O job escolhe a fila com um label:

```yaml
# kueue-job.yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: train-classifier
  namespace: team-nlp
  labels:
    kueue.x-k8s.io/queue-name: team-nlp-queue
spec:
  suspend: true
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: trainer
          image: myregistry.azurecr.io/trainer:v1.0
          resources:
            requests:
              cpu: "8"
              memory: 32Gi
            limits:
              nvidia.com/gpu: "1"
```

Sem o label `queue-name`, o Kueue ignora o job por padrão e ele vai direto pro scheduler, fora da fila. Exija o label com uma política de admissão, senão a fila é opcional.

Três limites desse exemplo:

- A quota do Kueue é um número que você digita, e não a quantidade de GPUs que existe. Se ela diz 16 e o Spot só entregou 6, o Kueue admite os jobs e os pods voltam a ficar `Pending`.
- Se todos os times dividem um ClusterQueue, o primeiro que encher ainda leva tudo. Pra garantir uma parte, crie um ClusterQueue por time e coloque todos no mesmo cohort (`cohortName`), assim a quota ociosa pode ser emprestada e retomada com `reclaimWithinCohort`.
- O `ResourceQuota` continua valendo. Se ele for menor do que o Kueue admite, o job sai da fila e falha ao criar os pods. Escolha um como limite principal de GPU e deixe o outro como teto mais folgado.

Os manifestos usam `v1beta2`. Tutoriais mais antigos usam `v1beta1`, que as CRDs atuais não servem mais. O AKS também tem uma [extensão gerenciada do Kueue](https://learn.microsoft.com/azure/aks/install-the-managed-kueue-extension-on-aks), em preview.

### Volcano: gang scheduling pra distributed training

Training distribuído precisa de múltiplas GPUs em múltiplos nós iniciando ao mesmo tempo. O scheduler padrão do Kubernetes pode agendar 3 dos 4 pods necessários e deixar todo mundo esperando pelo quarto.

O gang scheduling do Volcano resolve isso: ele só aloca os pods quando consegue alocar o número mínimo de uma vez.

```yaml
# distributed-training-volcano.yaml
apiVersion: batch.volcano.sh/v1alpha1
kind: Job
metadata:
  name: distributed-llm-training
  namespace: team-nlp
spec:
  minAvailable: 4
  schedulerName: volcano
  maxRetry: 3
  policies:
    - event: PodFailed
      action: RestartJob
    - event: PodEvicted
      action: RestartJob
  tasks:
    - replicas: 4
      name: worker
      template:
        spec:
          containers:
            - name: trainer
              image: myregistry.azurecr.io/llm-trainer:v1.0
              resources:
                requests:
                  cpu: "64"
                  memory: 512Gi
                  nvidia.com/gpu: "4"
                limits:
                  memory: 512Gi
                  nvidia.com/gpu: "4"
          restartPolicy: Never
```

`minAvailable: 4` diz ao Volcano pra não agendar nenhum worker até conseguir subir os quatro. Isso evita alocação parcial, em que alguns workers seguram GPU enquanto esperam o resto.

Gang scheduling cobre o começo, e não o resto da execução. Se um worker morre no meio, os outros costumam travar numa operação coletiva, segurando as GPUs. É pra isso que servem as políticas `RestartJob`: elas reiniciam o grupo inteiro, que retoma do último checkpoint. Sem checkpoint, recomeça do zero.

Kueue e Volcano se sobrepõem. O Kueue decide **quando** um job pode começar e deixa a alocação com o scheduler; o Volcano substitui o scheduler pros jobs dele e tem filas próprias. Rodar os dois com quotas independentes torna difícil explicar por que um job está esperando. A orientação da Microsoft é [escolher um como fila principal](https://learn.microsoft.com/azure/aks/best-practices-ml-ops#use-gang-scheduling-and-workload-queues). Comece pelo Kueue se o problema é dividir entre times, e pelo Volcano se é treino em vários nós.

> **GPU em Kubernetes pede um valor só.** Para recursos estendidos como `nvidia.com/gpu`, o valor normalmente vai em `limits` e o scheduler trata isso como reserva exclusiva. Se você também declarar em `requests`, os dois precisam ser iguais, senão a API rejeita o pod. Dividir uma GPU entre pods exige time-slicing, MPS ou MIG, configurado no nó.

## Quota e capacity management

### O stack de quotas

| Camada | Mecanismo | Quem gerencia |
|--------|-----------|---------------|
| Azure subscription | Regional vCPU quotas | Cloud admin (portal ou support request) |
| AKS cluster | Node pool scaling limits | Platform team |
| Kubernetes namespace | ResourceQuota objects | Platform team |
| Kueue | ClusterQueue nominal quotas | Platform team |
| Team-level | LocalQueue admission | Self-service dentro dos limites |

### Capacity reservation pra produção

```bash
# Reservar capacidade garantida pra inference
az capacity reservation group create \
  --resource-group rg-ai-platform \
  --name crg-inference-prod \
  --location eastus

az capacity reservation create \
  --resource-group rg-ai-platform \
  --capacity-reservation-group crg-inference-prod \
  --name cr-a100-inference \
  --sku Standard_NC24ads_A100_v4 \
  --capacity 4

CRG_ID=$(az capacity reservation group show \
  --resource-group rg-ai-platform \
  --capacity-reservation-group crg-inference-prod \
  --query id -o tsv)

# Sem essa associação, o node pool não usa a reserva
az aks nodepool add \
  --resource-group rg-ai-platform \
  --cluster-name aks-ai-prod \
  --name infgpu \
  --node-vm-size Standard_NC24ads_A100_v4 \
  --node-count 4 \
  --crg-id $CRG_ID
```

Você paga pela capacidade reservada usando ou não, em troca de ter as VMs quando precisar. Compare o custo da reserva ociosa com o custo de não conseguir escalar ou repor um nó no pico. Pra inference de pouco tráfego, pode não compensar.

Confira alguns pontos antes:

- A reserva consome sua quota de vCPU e só pode ser criada se a região tiver capacidade naquele momento.
- Nem todo tamanho com GPU é suportado. A NC A100 v4 está na [lista](https://learn.microsoft.com/azure/virtual-machines/capacity-reservation-overview), enquanto a série ND e a NCads H100 v5 não estão, em dezembro de 2026.
- O cluster AKS precisa de uma [identidade user-assigned](https://learn.microsoft.com/azure/aks/use-capacity-reservation-groups) com `Contributor` no resource group da reserva.
- Nós além da quantidade reservada rodam como on-demand comum, sem a garantia. Upgrade com surge cria nós extras, então conte com eles.

### Monitoramento de quota

```bash
# Verificar uso de quota GPU na região
az vm list-usage \
  --location eastus \
  --query "[?contains(localName, 'NC') || contains(localName, 'ND')].{Name:localName, Used:currentValue, Limit:limit}" \
  --output table
```

Quota é permissão, não capacidade. Mesmo com quota sobrando, a criação pode falhar com `AllocationFailed` ou `SkuNotAvailable` porque a região não tem máquina livre. O limite conta vCPUs por família, então divida pelas vCPUs do tamanho: 96 vCPUs de NC A100 v4 são quatro nós `Standard_NC24ads_A100_v4` ou um `Standard_NC96ads_A100_v4`.

## No próximo post

Plataforma operando com self-service, quotas e scheduling inteligente. E, mais importante, seu Slack para de virar fila manual de GPU. No próximo post, o foco é **Azure OpenAI em produção**: deployments, rate limiting, failover multi-região, content filtering e patterns de production readiness.

## Leitura complementar
- [Kubernetes ResourceQuota](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kueue](https://kueue.sigs.k8s.io/)
- [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que reúne a série inteira em ordem de leitura.*
