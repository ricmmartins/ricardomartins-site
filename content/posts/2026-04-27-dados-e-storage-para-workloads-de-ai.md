---
slug: "dados-e-storage-para-workloads-de-ai"
translationKey: "data-and-storage-for-ai-workloads"
aliases:
  - "/posts/dados-e-storage-para-workloads-de-ai/"
title: "Dados e storage para workloads de IA: o gargalo que ninguém vê"
description: "GPU cara parada esperando storage lento é um problema comum em infra de IA. Aprenda a diagnosticar data starvation, escolher o storage certo e montar um pipeline que mantém as GPUs alimentadas."
date: 2026-04-27T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - azure
  - storage
  - gpu
  - blobfuse2
  - azcopy
series:
  - "AI para Engenheiros de Infraestrutura"
---

Esse é o segundo post da série onde traduzo o mundo de IA pra linguagem de engenheiros de infraestrutura. No [primeiro post](/posts/ai-para-engenheiros-de-infraestrutura-por-que-ai-precisa-de-voce/), mostrei que IA é só mais um workload e que suas habilidades de infra já te deixam bem mais perto desse mundo do que parece.

Agora é hora de falar do gargalo que quase todo mundo descobre tarde demais: **storage**.

**tl;dr:** GPU cara parada muitas vezes significa dado chegando devagar. Pra treino de IA, storage e cache local decidem a utilização da GPU tanto quanto a placa que você comprou.

## A ligação de meia-noite

Você fez tudo certo. O time de ML pediu um cluster GPU e você entregou: oito NVIDIA A100 em dois nós, rede de alta banda, drivers CUDA atualizados. Deploy impecável. O time começou o primeiro job de treinamento sexta às 18h e você foi pra casa tranquilo.

Seu celular toca à meia-noite. O lead de data science está irritado: *"As GPUs não estão funcionando. O treinamento que deveria levar quatro horas nem terminou o primeiro epoch."*

Você acessa remotamente e puxa as métricas:

- **GPU utilization**: 12%
- **GPU memory**: um terço do total
- **Throughput de leitura do share**: arrastando a 60 MB/s

O time colocou 2 TB de imagens de treinamento num share HDD do Azure Files montado via SMB. Sua camada de storage está **matando de fome** o hardware mais caro do ambiente.

O número não é aleatório. Em shares HDD, um arquivo sozinho chega no máximo a [60 MiB/s e 1.000 IOPS](https://learn.microsoft.com/azure/storage/files/storage-files-scale-targets). Um dataset empacotado em poucos arquivos grandes, lidos um de cada vez, bate nesse teto por maior que seja o share. A 60 MB/s, uma passada por 2 TB leva mais de nove horas. A estimativa de quatro horas nunca foi possível.

Times investem pesado em GPU e descobrem depois que o pipeline de dados, justamente a parte pela qual **nós** de infra respondemos, é o gargalo real.

## Por que tudo começa com dados

Todo sistema de IA, de um classificador simples até um LLM de trilhões de parâmetros, depende da mesma conta:

**Dados + Modelo + Compute = IA**

Tira qualquer um dos três e não sobra nada. O ponto que muita gente demora pra enxergar é outro: dos três componentes, **dados são o que encosta em infraestrutura o tempo inteiro**. O modelo é código. Compute você provisiona e deixa rodando. Já os dados precisam ser ingeridos, armazenados, preparados, servidos pro treinamento e entregues na inferência. Cada etapa dessas cai no seu colo.

| Conceito de infra | Equivalente em IA | Por que importa |
|-------------------|-------------------|-----------------|
| Storage account / volume | Repositório de dataset | Onde os dados brutos vivem antes do modelo ver |
| Read throughput (MB/s) | Velocidade do data loader | Determina quão rápido as GPUs recebem batches de treinamento |
| IOPS | Amostras por segundo | Workloads com arquivos pequenos, como imagens, pedem IOPS alto |
| Storage tiers (Hot/Cool/Archive) | Estágios do ciclo de vida | Hot pra treino ativo, Cool pra datasets concluídos, Archive pra compliance |
| NFS/SMB mount | Acesso POSIX pra frameworks | PyTorch e TensorFlow esperam semântica de filesystem |
| Criptografia em repouso | Compliance de proteção de dados | Obrigatório pra PII, dados médicos e financeiros |

Se você já gerencia storage, rede e controle de acesso, você entende uma boa parte do data stack de IA. O que muda é a intensidade. Workloads de IA apertam throughput de leitura, IOPS e I/O sequencial com uma força que poucas aplicações tradicionais conseguem imitar.

## Data starvation: o gargalo invisível

Quando o data loader não entrega batches rápido o bastante, a GPU fica parada esperando dados. Isso se chama *data starvation*. Na prática, seu cluster de GPU vira um aquecedor caro.

### Como diagnosticar

Se um data scientist reportar GPU utilization estranhamente baixa, **olhe cedo pro caminho dos dados**. É rápido de descartar, e os suspeitos de sempre são estes:

1. Dados de treinamento em **Standard HDD** ou em um share Standard subdimensionado
2. Mount remoto **sem cache**
3. Cache do BlobFuse2 apontando pro **disco do sistema operacional** em vez do NVMe local

Sinais clássicos de data starvation:

```bash
# GPU utilization: quedas repetidas pra perto de zero entre batches sugerem GPU esperando
nvidia-smi dmon -s u -d 5

# Discos locais e cache em NVMe (iostat não enxerga mounts SMB, NFS ou BlobFuse2)
iostat -x 1 5

# Dataset remoto: throughput chegando pela rede
sar -n DEV 1 5

# Detalhe por mount em NFS e SMB
nfsiostat 1 5
cat /proc/fs/cifs/Stats
```

O mount remoto é onde muita gente se engana. Share SMB, share NFS e mount do BlobFuse2 não são block devices, então o `iostat` pode mostrar o disco ocioso enquanto o job espera a rede. Olhe o `sar` e as estatísticas do mount antes de inocentar o storage.

O padrão de diagnóstico costuma ser esse:

| GPU Util | CPU Util | Disk I/O | Diagnóstico |
|----------|----------|----------|-------------|
| Baixa | Baixa, com `iowait` alto | Alto | **Data starvation** em disco local: muitas vezes é o cache no disco do sistema operacional |
| Baixa | Baixa | Baixo, com a rede estacionada num teto | **Data starvation** em mount remoto: limite do share, da conta ou da rede da VM |
| Baixa | Alta | Baixo | Preprocessing de CPU virou gargalo |
| Alta | Alta | Alto | Tudo funcionando como deveria, sistema balanceado |
| Baixa | Baixa | Baixo, com pouco tráfego de rede | Problema no código do modelo, na sincronização entre GPUs ou no batch size |

Pra confirmar, rode o mesmo passo de treino com dados sintéticos gerados em memória. Se a GPU utilization subir e o tempo por passo cair, o problema está no caminho dos dados. Se nada mudar, pare de mexer no storage e olhe o código do modelo e a comunicação entre GPUs.

## Escolhendo o storage certo: a matriz de decisão

Essa é a decisão de maior impacto na performance de um workload de IA. O mapa, em geral, é este:

| Storage | Melhor pra | Throughput | Latência | Custo | Não use quando |
|---------|-----------|------------|----------|-------|----------------|
| **Blob Storage** | Datasets, artefatos, checkpoints | Sem teto fixo por conta em contas standard; os limites valem por blob e por prefixo | Moderada (ms) | Baixo (~$0.018/GB/mês em Hot LRS, East US 2, dezembro de 2026) | Precisa de POSIX nativo sem mount |
| **Data Lake Gen2** | Pipelines analíticos, datasets versionados | Mesma plataforma do Blob | Moderada (ms) | Baixo | Workload simples que não precisa de ACLs granulares |
| **NVMe local** | Scratch de treinamento, cache do data loader | GB/s por disco, varia com o tamanho da VM | Ultra-baixa (μs) | Incluído na VM | Precisa de persistência: dados somem na desalocação |
| **Azure Files (NFS)** | Datasets compartilhados entre nós | Até ~10 GiB/s por share SSD, conforme o provisionado; ~2 GiB/s por arquivo | Baixa a moderada | Moderado | Workload single-node onde NVMe local basta |
| **Azure Files (SMB)** | Compatibilidade legacy, Windows | Até ~10 GiB/s por share SSD, conforme o provisionado; ~3 GiB/s por arquivo | Moderada | Moderado | Treinamento Linux de alta performance |
| **Cosmos DB** | Feature stores, inferência em tempo real | N/A (baseado em request) | Single-digit ms | Mais alto | Armazenar datasets brutos de treinamento |

Material mais antigo fala num teto fixo de 60 Gbps por storage account. Em contas standard, o Blob hoje [escala com o volume de dados](https://learn.microsoft.com/azure/storage/common/scalability-targets-standard-account), e os limites que doem têm escopo menor: cerca de 5.500 leituras por segundo num mesmo blob e 3.500 escritas por segundo num mesmo prefixo particionado. Acima disso você recebe `503`. Milhões de imagens pequenas embaixo de um único prefixo quente chegam nesse limite bem antes de faltar banda. Empacotar amostras em shards maiores (WebDataset, TFRecord, Parquet), espalhar prefixos e fazer retry com backoff exponencial ajudam.

Um padrão de produção comum é a **abordagem de duas camadas**: dados brutos em Blob Storage ou Data Lake Gen2 pela durabilidade e pelo custo, depois staging dos dados quentes em NVMe local pela performance.

**Blob é seu warehouse. NVMe é sua bancada de trabalho.**

Esse padrão perde força quando muitos nós precisam do mesmo dataset grande ao mesmo tempo, ou quando os dados quentes não cabem no disco local. Cada nó baixa a própria cópia, e o job espera. Nesse caso, olhe o [Azure Managed Lustre](https://learn.microsoft.com/azure/azure-managed-lustre/), um filesystem paralelo compartilhado que importa do Blob e exporta pra ele. Você paga pela capacidade provisionada mesmo sem job rodando, então ele faz sentido quando as GPUs que mantém ocupadas custam mais do que o filesystem.

> **Nunca use o hot path do treino em Standard HDD.** Os limites por arquivo e a latência combinam mal com um data loader que lê milhares de amostras por segundo. Quanto você precisa depende do modelo: multiplique amostras por segundo pelo tamanho médio da amostra e depois pelo número de GPUs.

## O padrão recomendado: Blob + NVMe + BlobFuse2

A maioria dos frameworks de ML, como PyTorch e TensorFlow, espera dados de treinamento acessíveis por um caminho de filesystem. **BlobFuse2** é o driver que monta containers do Azure Blob Storage como diretório local em Linux.

O BlobFuse2 tem dois modos de cache, e aqui vale escolher com cuidado:

- **File cache**: baixa o arquivo inteiro pro cache local antes de atender leituras. É o modo que faz mais sentido pra treinamento quando o dataset é relido em múltiplos epochs e cabe no disco local. O primeiro `open()` de cada arquivo espera o download inteiro, então o primeiro epoch é lento se você não fizer preload.
- **Block cache (streaming)**: lê em blocos sem baixar o arquivo completo. Faz mais sentido pra preprocessing ou inferência em arquivos grandes.

### Preparar o NVMe local

Não assuma que `/mnt/resource` é NVMe. Em muitos tamanhos ele é o temp disk comum, e os discos NVMe aparecem separados, crus e sem formatação. A [NC A100 v4](https://learn.microsoft.com/azure/virtual-machines/sizes/gpu-accelerated/nca100v4-series), por exemplo, tem um temp disk pequeno e mais um a quatro discos NVMe de 960 GiB.

```bash
# Discos NVMe locais aparecem com o modelo "Microsoft NVMe Direct Disk"
lsblk -d -o NAME,SIZE,MODEL,MOUNTPOINT

# Exemplo com dois discos locais em RAID 0. Confira os nomes acima antes:
# o mkfs apaga o que estiver no dispositivo.
sudo mdadm --create /dev/md0 --level=0 --raid-devices=2 /dev/nvme0n1 /dev/nvme1n1
sudo mkfs.xfs /dev/md0
sudo mkdir -p /mnt/nvme
sudo mount /dev/md0 /mnt/nvme
```

Com um disco só, pule o `mdadm` e formate o dispositivo direto. RAID 0 não tem redundância, o que é aceitável pra cache. Os discos voltam [crus depois de um stop/deallocate](https://learn.microsoft.com/azure/virtual-machines/enable-nvme-temp-faqs), então coloque esses passos no script de inicialização da VM. Se alguém esquecer, `/mnt/nvme` vira uma pasta comum no disco do sistema operacional e o cache enche esse disco.

### Montar com file cache pra treinamento

Um `config.yaml` mínimo, com managed identity:

```yaml
components:
  - libfuse
  - file_cache
  - attr_cache
  - azstorage

file_cache:
  path: /mnt/nvme/blobfuse2cache
  timeout-sec: 86400      # mantém os arquivos entre epochs
  max-size-mb: 800000     # deixe folga no disco

azstorage:
  type: adls              # use "block" se a conta não tem namespace hierárquico
  account-name: <storage-account>
  container: training-data
  mode: msi
  # appid: <client-id>    # necessário com identidade user-assigned
```

O `timeout-sec` pesa mais do que parece. O padrão é de dois minutos, então arquivos do primeiro epoch podem sair do cache antes do segundo e ser baixados de novo.

```bash
# Cria diretório de cache no NVMe local
sudo mkdir -p /mnt/nvme/blobfuse2cache

# Cria ponto de montagem
sudo mkdir -p /mnt/training-data

# Monta com file cache. --allow-other deixa o usuário do treino ler um mount feito com sudo
sudo blobfuse2 mount /mnt/training-data \
  --config-file=./config.yaml \
  --tmp-path=/mnt/nvme/blobfuse2cache \
  --allow-other
```

### Preload: dados prontos antes do treinamento começar

```bash
# Monta com preload: baixa dados pro cache no momento da montagem
sudo blobfuse2 mount /mnt/training-data \
  --config-file=./config.yaml \
  --tmp-path=/mnt/nvme/blobfuse2cache \
  --allow-other \
  --preload
```

> **Atenção**: `--preload` deixa o mount [read-only e desliga a remoção automática do cache](https://learn.microsoft.com/azure/storage/blobs/blobfuse2-configure-caching). O container inteiro precisa caber no disco de cache. Se não couber, a carga para no meio e os arquivos que ficaram de fora não abrem até você liberar espaço na mão. Os 2 TB da história não cabem num único NVMe de 960 GiB. Escreva checkpoints por outro mount.

> **Dica**: aponte `--tmp-path` pro NVMe local da VM, e não pro disco do sistema operacional. Confirme com `df -h /mnt/nvme/blobfuse2cache` antes de começar o job.

### AzCopy pra ingestão de dados em massa

Quando você precisa mover datasets grandes pro Azure, ou entre storage accounts, AzCopy costuma ser o caminho mais rápido. Ele paraleliza transferências, faz retry automático e retoma uploads interrompidos.

```bash
# Login com Microsoft Entra ID
azcopy login

# Copia o conteúdo do diretório pra v1/ (sem o *, o AzCopy cria v1/local-dataset/)
azcopy copy './local-dataset/*' \
  "https://${STORAGE_ACCOUNT}.blob.core.windows.net/training-data/v1/" \
  --recursive

# Copia entre storage accounts (server-side, sem download local)
azcopy copy \
  "https://<source-account>.blob.core.windows.net/<container>" \
  "https://<dest-account>.blob.core.windows.net/<container>" \
  --recursive
```

> **Dica**: use `--cap-mbps` quando quiser limitar throughput no horário comercial e liberar tudo à noite.

## Segurança: embutida, não colada depois

Workloads de IA mexem com alguns dos dados mais sensíveis da organização: registros de clientes, imagens médicas, transações financeiras, corpora de texto proprietário.

Três regras eu trato como inegociáveis:

**1. Managed identities + RBAC, sempre.**

Esqueça storage account keys. São estáticas, compartilháveis e chatas de rotacionar. Managed identities ficam presas a recursos específicos, rotacionam sozinhas e ainda deixam trilha de auditoria.

```bash
# Atribui Storage Blob Data Reader pra managed identity de uma VM
az role assignment create \
  --role "Storage Blob Data Reader" \
  --assignee-object-id <managed-identity-principal-id> \
  --assignee-principal-type ServicePrincipal \
  --scope "/subscriptions/<sub-id>/resourceGroups/<rg>/providers/Microsoft.Storage/storageAccounts/<account>"
```

**2. Classifique antes de ingerir.**

Antes de qualquer dado entrar no pipeline de treinamento, responda a pergunta chata: é público, interno, confidencial ou restrito? Sua arquitetura de storage precisa refletir isso com isolamento de rede, criptografia e controles de acesso.

**3. Combata shadow data sprawl.**

Data scientist adora copiar dado pra máquina local, drive compartilhado ou storage account paralela pra um "teste rápido". Use Azure Policy pra restringir criação de storage accounts e Microsoft Purview pra localizar cópias fora dos lugares aprovados.

## Mãos na massa: storage otimizado pra IA de ponta a ponta

Vamos montar um fluxo completo: provisionar, transferir, montar e validar. A storage account nasce com shared key desligada, então o acesso aos dados passa pelo Microsoft Entra ID: seu usuário no upload, a managed identity da VM no mount.

### 1. Cria a storage account com Data Lake Gen2

```bash
RESOURCE_GROUP="rg-ai-training"
LOCATION="eastus2"
STORAGE_ACCOUNT="staitraining$(openssl rand -hex 4)"

az group create \
  --name $RESOURCE_GROUP \
  --location $LOCATION

az storage account create \
  --name $STORAGE_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --sku Standard_LRS \
  --kind StorageV2 \
  --enable-hierarchical-namespace true \
  --min-tls-version TLS1_2 \
  --allow-blob-public-access false \
  --allow-shared-key-access false
```

### 2. Configura RBAC (sem keys)

```bash
USER_OBJECT_ID=$(az ad signed-in-user show --query id -o tsv)

az role assignment create \
  --role "Storage Blob Data Contributor" \
  --assignee-object-id $USER_OBJECT_ID \
  --assignee-principal-type User \
  --scope "/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.Storage/storageAccounts/$STORAGE_ACCOUNT"

# A VM que monta os dados precisa da própria role
VM_NAME="<nome-da-vm-gpu>"
VM_PRINCIPAL_ID=$(az vm identity assign \
  --name $VM_NAME \
  --resource-group $RESOURCE_GROUP \
  --query systemAssignedIdentity -o tsv)

az role assignment create \
  --role "Storage Blob Data Reader" \
  --assignee-object-id $VM_PRINCIPAL_ID \
  --assignee-principal-type ServicePrincipal \
  --scope "/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.Storage/storageAccounts/$STORAGE_ACCOUNT"
```

> Role assignments podem levar [até 10 minutos](https://learn.microsoft.com/azure/storage/blobs/assign-azure-role-data-access) pra propagar. Um `403` logo depois desse passo costuma ser falta de espera, e não role errada. A VM que grava checkpoints precisa de `Storage Blob Data Contributor` no container de checkpoints.

### 3. Cria container e transfere dados

```bash
az storage container create \
  --account-name $STORAGE_ACCOUNT \
  --name training-data \
  --auth-mode login

# Pra datasets grandes, use AzCopy
azcopy login
azcopy copy './local-dataset/*' \
  "https://${STORAGE_ACCOUNT}.blob.core.windows.net/training-data/v1/" \
  --recursive
```

### 4. Monta com BlobFuse2 e cache em NVMe

Na VM com GPU, com o NVMe já montado em `/mnt/nvme` e o `config.yaml` preenchido como acima:

```bash
sudo mkdir -p /mnt/nvme/blobfuse2cache
sudo mkdir -p /mnt/training-data

sudo blobfuse2 mount /mnt/training-data \
  --config-file=./config.yaml \
  --tmp-path=/mnt/nvme/blobfuse2cache \
  --allow-other \
  --preload
```

### 5. Valida que o pipeline está alimentando as GPUs

```bash
# Verifica que os dados estão acessíveis
ls /mnt/training-data/v1/ | head -20

# Durante o treinamento, monitora GPU vs I/O
nvidia-smi dmon -s u -d 5 &
iostat -x 1 5
```

Se a GPU utilization ficar estável e o tempo por passo bater com o do teste com dados sintéticos, o pipeline está dando conta. Cuidado com o `%util` do `iostat`: NVMe atende muitas requisições em paralelo, então 100% ali quer dizer que o disco esteve ocupado o tempo todo, o que é diferente de estar no limite. Compare throughput e `r_await`.

## Checklist de saída

Antes de entregar storage pra um workload de IA:

- [ ] A camada quente do treino usa **NVMe local, share SSD ou cache local bem dimensionado**
- [ ] O cache do BlobFuse2 aponta pro **NVMe local** (conferido com `lsblk` e `df`), não pro disco do sistema operacional
- [ ] O acesso usa **managed identity + RBAC**, sem storage keys
- [ ] Os dados foram classificados **antes** de entrar no pipeline
- [ ] O storage foi pensado pro **crescimento do dataset** (versões, cópias aumentadas e checkpoints), e os dados quentes ainda cabem no NVMe
- [ ] Existem alertas de **throughput e IOPS** configurados
- [ ] Os checkpoints voltam pro **Blob Storage** por um caminho com escrita, separado do mount com preload

## Fechando o loop

Na próxima ligação de meia-noite, antes de culpar a GPU, você vai olhar pro throughput, pro cache local e pro tipo de storage. Se a leitura estiver arrastando e a GPU em 12%, você já sabe por onde começar.

## Leitura complementar

- [Scalability and performance targets for standard storage accounts](https://learn.microsoft.com/azure/storage/common/scalability-targets-standard-account)
- [Blob Storage scalability and performance targets](https://learn.microsoft.com/azure/storage/blobs/scalability-targets)
- [Blobfuse2 Preload](https://github.com/Azure/azure-storage-fuse/wiki/Blobfuse2%E2%80%90Preload)

## No próximo post

Agora que você entende como os dados fluem por um sistema de IA, e como suas decisões de storage mudam direto a performance do treinamento, faz sentido olhar pro compute que consome tudo isso. No próximo post eu vou falar sobre **GPUs, famílias de VMs e arquitetura de cluster**, e por que storage bem resolvido é só metade da história.

O livro completo está disponível de graça em [ai4infra.com](https://ai4infra.com).

---

*Esse post faz parte da série **IA para Engenheiros de Infraestrutura**, baseada no livro [AI for Infrastructure Professionals](https://ai4infra.com). Novos posts toda semana.*

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que reúne a série inteira em ordem de leitura.*
