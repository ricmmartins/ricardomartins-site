---
slug: "mlops-ciclo-de-vida-do-modelo-pra-quem-e-de-infra"
translationKey: "mlops-model-lifecycle-for-infra-engineers"
aliases:
  - "/posts/mlops-ciclo-de-vida-do-modelo-pra-quem-e-de-infra/"
title: "MLOps: ciclo de vida do modelo pra quem é de infra"
description: "Um data scientist te manda model_final_v2_FIXED.pt e diz 'coloca em produção'. Soa familiar? MLOps é o mesmo CI/CD que você já conhece, aplicado a modelos de ML."
date: 2026-05-13T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - azure
  - mlops
  - azure-ml
  - mlflow
  - cicd
  - github-actions
series:
  - "AI para Engenheiros de Infraestrutura"
---

Sexto post da série. No [anterior](/infrastructure-as-code-para-ai-automatizando-gpu-clusters/), automatizamos provisioning de clusters GPU. Agora entra a parte que começa **depois** do hardware pronto: como um modelo sai do "funciona no meu notebook" e vira algo que roda em produção com SLA.

**tl;dr:** Modelo não é arquivo solto. Registre versão, valide em staging, publique com canary e deixe rollback pronto.

## O modelo que chegou sem certidão de nascimento

Um data scientist manda uma mensagem no canal do time com um link pra um shared drive: *"Aqui está o modelo. É um checkpoint PyTorch de 15 GB. Precisamos em produção até sexta."*

Você abre a pasta e encontra um único arquivo: `model_final_v2_FIXED.pt`.

Começa a perguntar. Qual versão? Treinado com quais dados? Plano de rollback se as predições derem errado? SLAs de latência e throughput? Qual framework e versão de CUDA? As respostas são vagas. *"É o último. Funciona na minha máquina. Só coloca atrás de uma API."*

Tem uma pergunta de segurança aí também. Um arquivo `.pt` costuma ser um pickle do Python, e [abrir um pickle de origem não confiável pode executar código arbitrário](https://docs.pytorch.org/docs/stable/generated/torch.load.html). Peça os pesos em `safetensors`, ou carregue com `weights_only=True`, antes de esse arquivo chegar perto de uma identidade de produção.

Esse filme você já viu antes, só com atores diferentes. Developers costumavam te dar um binário compilado e dizer "deploya isso". Esse caos levou a indústria a construir container registries, pipelines CI/CD, semantic versioning e rollback automatizado. Modelos são o mesmo tipo de artefato: grandes, versionados, dependentes de ambiente. Merecem o mesmo lifecycle management.

## Modelos são artefatos: trate como tal

Se você já puxou uma imagem de um container registry, tageou um release no Git, ou promoveu um build de staging pra produção, já entende os conceitos básicos de lifecycle de modelo.

| Conceito de Infra | Equivalente ML |
|-------------------|----------------|
| Container image | Model checkpoint (arquivo de pesos) |
| Container registry (ACR) | Model registry (Azure ML, MLflow) |
| CI build | Training run |
| CD release pipeline | Model deployment pipeline |
| Dockerfile (build manifest) | Training config (hyperparameters, data version, framework version) |
| Artifact signature | Model provenance e lineage |
| Blue/green deployment | A/B testing com traffic splitting |

Um arquivo de modelo sem metadados é como uma container image sem tag. Você pode deployar, mas não reproduzir, auditar, ou fazer rollback seguro.

## Model registries

O registry vira a referência oficial pros modelos da organização. Ele guarda o artefato e metadados como versão, tags e o run que gerou o modelo. Mas só sabe o que você registra: um modelo registrado a partir de um arquivo no laptop de alguém tem versão, só que sem lineage.

### Azure Machine Learning Model Registry

```bash
# Registrar modelo de arquivo local
az ml model create \
  --name sentiment-classifier \
  --version 3 \
  --path ./outputs/model.pt \
  --type custom_model \
  --tags task=sentiment framework=pytorch \
  --resource-group ml-prod-rg \
  --workspace-name ml-prod-ws

# Listar versões do modelo
az ml model list \
  --name sentiment-classifier \
  --resource-group ml-prod-rg \
  --workspace-name ml-prod-ws \
  --output table

# Ver lineage: qual job produziu esse modelo (vazio se foi registrado de arquivo local)
az ml model show \
  --name sentiment-classifier \
  --version 3 \
  --resource-group ml-prod-rg \
  --workspace-name ml-prod-ws \
  --query job_name \
  --output tsv
```

Pra manter lineage, [registre a partir do output do job](https://learn.microsoft.com/azure/machine-learning/how-to-manage-models?view=azureml-api-2) em vez de um caminho local: `--path azureml://jobs/<job-name>/outputs/artifacts/paths/model/`. É isso que permite responder "treinado com quais dados?" seis meses depois.

### MLflow (open-source, multi-framework)

MLflow é o padrão open-source pra experiment tracking e model management. Framework-agnostic, wrapa PyTorch, TensorFlow, scikit-learn. Azure ML integra nativamente com MLflow.

```bash
# Servidor MLflow local (dev/test)
mlflow server \
  --backend-store-uri sqlite:///mlflow.db \
  --default-artifact-root ./mlruns \
  --host 127.0.0.1 --port 5000
```

O tracking server vem sem autenticação por padrão. Subir em `0.0.0.0` deixa qualquer um que alcance a porta ler e alterar seu registry, então mantenha em localhost até ter autenticação e TLS na frente.

Registro e alias passam pela API Python. O comando `mlflow models` só serve, empacota e executa modelos:

```python
import mlflow
from mlflow import MlflowClient

mlflow.set_tracking_uri("http://127.0.0.1:5000")

# Registra o modelo logado em um run
version = mlflow.register_model("runs:/<run-id>/model", "sentiment-classifier")

# Aponta o alias production pra essa versão
client = MlflowClient()
client.set_registered_model_alias("sentiment-classifier", "production", version.version)

# Quem serve o modelo carrega pelo alias
model = mlflow.pyfunc.load_model("models:/sentiment-classifier@production")
```

Alias é um ponteiro. Mover o alias muda o que o próximo `load_model` devolve, mas um processo que já carregou a versão antiga continua servindo ela até recarregar. Registre no deployment a versão resolvida, senão você não sabe qual está rodando.

Uma diferença no Azure ML: o registry compatível com MLflow [documenta stages, não aliases](https://learn.microsoft.com/azure/machine-learning/how-to-manage-models-mlflow?view=azureml-api-2), e stages não servem pra fazer deploy. Lá, faça deploy por versão explícita, como o pipeline abaixo.

### Container Registry pra model serving

Quando modelos são servidos via containers (vLLM, NVIDIA Triton, um wrapper em FastAPI), a imagem vira o artefato deployável. Evite começar algo novo em TorchServe, que [não tem mais manutenção ativa](https://github.com/pytorch/serve) nem recebe patch de segurança.

```bash
# Build e push do container de serving
az acr build \
  --registry mlmodelsacr \
  --image sentiment-classifier:v3 \
  --file Dockerfile.serve .

# Verificar imagem
az acr repository show-tags \
  --name mlmodelsacr \
  --repository sentiment-classifier \
  --output table
```

### Qual registry usar?

| Critério | Azure ML Registry | MLflow Registry | ACR (Container) |
|----------|-------------------|-----------------|-----------------|
| **Melhor pra** | Times Azure-native | Multi-cloud / OSS | Serving containerizado |
| **Versionamento** | Built-in, imutável | Built-in com aliases | Tags podem ser sobrescritas; fixe o digest ou trave a tag |
| **Lineage tracking** | Profundo (jobs, data, env) | Run-level | Dockerfile only |
| **Infra overhead** | Managed | Self-hosted ou Azure ML | Managed (ACR) |
| **Quando evitar** | Necessidade multi-cloud | Precisa deep Azure integration | Modelos sem containers |

> **Cuidado:** Nunca use shared file systems ou blob storage como "registry". Sem versões imutáveis e APIs de metadata, você acaba com `model_final_v2_FIXED_actually_final.pt`.

## CI/CD pra modelos: o pipeline de promoção

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 320" role="img" aria-labelledby="mlops-pipeline-title mlops-pipeline-desc">
<title id="mlops-pipeline-title">Pipeline de promoção de modelos</title>
<desc id="mlops-pipeline-desc">Diagrama com os stages DEV, STAGING e PRODUCTION, mostrando responsabilidades e infraestrutura de cada etapa.</desc>
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<style>
.title { font-family:"Segoe UI", Arial, sans-serif; font-size:14px; font-weight:bold; fill:#222; }
.label { font-family:"Segoe UI", Arial, sans-serif; font-size:12px; font-weight:bold; fill:#222; }
.desc { font-family:"Segoe UI", Arial, sans-serif; font-size:10px; fill:#555; }
.primary { fill:#dae8fc; stroke:#6c8ebf; stroke-width:1.5; }
.success { fill:#d5e8d4; stroke:#82b366; stroke-width:1.5; }
.warning { fill:#fff2cc; stroke:#d6b656; stroke-width:1.5; }
.neutral { fill:#f5f5f5; stroke:#666666; stroke-width:1.5; }
.arrow { stroke:#666666; stroke-width:1.5; fill:none; marker-end:url(#arrow); }
.link { stroke:#666666; stroke-width:1.5; fill:none; }
</style>
<g>
<rect class="primary" x="40" y="30" width="240" height="118" rx="8" />
<text class="title" x="160" y="70.5" text-anchor="middle">DEV</text>
<text class="label" x="160" y="85.5" text-anchor="middle">Train</text>
<text class="label" x="160" y="100.5" text-anchor="middle">Track</text>
<text class="label" x="160" y="115.5" text-anchor="middle">Version</text>
<line class="link" x1="160" y1="154" x2="160" y2="196" />
<rect class="neutral" x="40" y="190" width="240" height="98" rx="6" />
<text class="label" x="160" y="220.5" text-anchor="middle">Infra</text>
<text class="desc" x="160" y="235.5" text-anchor="middle">GPU Compute</text>
<text class="desc" x="160" y="250.5" text-anchor="middle">Blob Storage</text>
<text class="desc" x="160" y="265.5" text-anchor="middle">Experiment Tracking</text>
</g>
<g>
<path class="arrow" d="M 286 89 L 376 89" />
<rect class="warning" x="370" y="30" width="240" height="118" rx="8" />
<text class="title" x="490" y="70.5" text-anchor="middle">STAGING</text>
<text class="label" x="490" y="85.5" text-anchor="middle">Validate</text>
<text class="label" x="490" y="100.5" text-anchor="middle">Benchmark</text>
<text class="label" x="490" y="115.5" text-anchor="middle">Security</text>
<line class="link" x1="490" y1="154" x2="490" y2="196" />
<rect class="neutral" x="370" y="190" width="240" height="98" rx="6" />
<text class="label" x="490" y="220.5" text-anchor="middle">Infra</text>
<text class="desc" x="490" y="235.5" text-anchor="middle">Inference Infra</text>
<text class="desc" x="490" y="250.5" text-anchor="middle">Test Data Access</text>
<text class="desc" x="490" y="265.5" text-anchor="middle">Isolated Network</text>
</g>
<g>
<path class="arrow" d="M 616 89 L 706 89" />
<rect class="success" x="700" y="30" width="240" height="118" rx="8" />
<text class="title" x="820" y="70.5" text-anchor="middle">PRODUCTION</text>
<text class="label" x="820" y="85.5" text-anchor="middle">Serve</text>
<text class="label" x="820" y="100.5" text-anchor="middle">Monitor</text>
<text class="label" x="820" y="115.5" text-anchor="middle">Auto-rollback</text>
<line class="link" x1="820" y1="154" x2="820" y2="196" />
<rect class="neutral" x="700" y="190" width="240" height="98" rx="6" />
<text class="label" x="820" y="213" text-anchor="middle">Infra</text>
<text class="desc" x="820" y="228" text-anchor="middle">Load Balanced</text>
<text class="desc" x="820" y="243" text-anchor="middle">Multi-replica</text>
<text class="desc" x="820" y="258" text-anchor="middle">Prod Network</text>
<text class="desc" x="820" y="273" text-anchor="middle">SLA-bound</text>
</g>
</svg>

### Validation gates entre stages

| Gate | O que verifica | Infra necessária |
|------|---------------|-----------------|
| **Accuracy threshold** | Métricas ≥ baseline (ex: F1 > 0.92) | Storage de test dataset, compute pra avaliação |
| **Latency benchmark** | P95 ≤ SLA (ex: < 200ms) | Infra de load testing |
| **Throughput test** | Requests/sec ≥ target sob carga | Load generator (k6, Locust) |
| **Security scan** | Sem deps vulneráveis, artefato assinado | Container scanning (Defender) |
| **Cost estimate** | Custo projetado dentro do budget | Cost modeling baseado no SKU |

### GitHub Actions workflow pra deploy de modelo

O workflow abaixo assume que os endpoints já existem e que os arquivos base de deployment estão versionados no repositório. O login usa OIDC, então não há client secret guardado no GitHub.

```yaml
name: Model Deployment Pipeline

on:
  workflow_dispatch:
    inputs:
      model_name:
        description: 'Model name in registry'
        required: true
      model_version:
        description: 'Model version to deploy'
        required: true
      stable_deployment:
        description: 'Deployment serving production now (e.g. prod-2)'
        required: true

permissions:
  id-token: write
  contents: read

env:
  AZURE_RG: ml-prod-rg
  AZURE_ML_WS: ml-prod-ws

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - name: Install Azure ML CLI extension
        run: az extension add --name ml --yes
      - name: Download model from registry
        run: |
          az ml model download \
            --name ${{ inputs.model_name }} \
            --version ${{ inputs.model_version }} \
            --download-path ./model \
            --resource-group ${{ env.AZURE_RG }} \
            --workspace-name ${{ env.AZURE_ML_WS }}
      - name: Run accuracy validation
        run: |
          python scripts/validate_model.py \
            --model-path ./model \
            --test-data ./data/holdout.csv \
            --min-accuracy 0.92

  deploy-staging:
    needs: validate
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - name: Install Azure ML CLI extension
        run: az extension add --name ml --yes
      - name: Deploy to staging endpoint
        run: |
          az ml online-deployment create \
            --file ./.azureml/staging-deployment.yml \
            --name staging-${{ inputs.model_version }} \
            --endpoint-name sentiment-staging \
            --set model=azureml:${{ inputs.model_name }}:${{ inputs.model_version }} \
                  instance_type=Standard_NC4as_T4_v3 \
                  instance_count=1 \
            --resource-group ${{ env.AZURE_RG }} \
            --workspace-name ${{ env.AZURE_ML_WS }}
      - name: Smoke test staging
        run: |
          az ml online-endpoint invoke \
            --name sentiment-staging \
            --deployment-name staging-${{ inputs.model_version }} \
            --request-file tests/sample-request.json \
            --resource-group ${{ env.AZURE_RG }} \
            --workspace-name ${{ env.AZURE_ML_WS }}

  deploy-production:
    needs: deploy-staging
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - name: Install Azure ML CLI extension
        run: az extension add --name ml --yes
      - name: Deploy canary (10% traffic)
        run: |
          az ml online-deployment create \
            --file ./.azureml/prod-deployment.yml \
            --name prod-${{ inputs.model_version }} \
            --endpoint-name sentiment-prod \
            --set model=azureml:${{ inputs.model_name }}:${{ inputs.model_version }} \
                  instance_type=Standard_NC4as_T4_v3 \
                  instance_count=2 \
            --resource-group ${{ env.AZURE_RG }} \
            --workspace-name ${{ env.AZURE_ML_WS }}

          az ml online-endpoint update \
            --name sentiment-prod \
            --traffic "${{ inputs.stable_deployment }}=90 prod-${{ inputs.model_version }}=10" \
            --resource-group ${{ env.AZURE_RG }} \
            --workspace-name ${{ env.AZURE_ML_WS }}
```

**Tradução infra ↔ IA:** Isso é seu pipeline blue/green, mas pra model weights ao invés de container images. O `--traffic` funciona como weighted routing: você desloca um percentual de requests pro novo modelo enquanto o antigo continua servindo.

Alguns detalhes quebram esse pipeline mesmo com cada comando certo.

O subject do OIDC muda com o environment. Os dois primeiros jobs apresentam o subject da branch (`repo:<org>/<repo>:ref:refs/heads/main`). O job de produção, por usar `environment: production`, apresenta `repo:<org>/<repo>:environment:production`. Você precisa de uma federated credential pra cada um, senão produção falha no login depois de staging ter passado.

Um deployment novo recebe 0% do tráfego. Sem o smoke test, staging só prova que o container subiu. Chamar com `--deployment-name` funciona mesmo sem tráfego atribuído. Rode os gates de latência e throughput contra ele também.

O canary precisa de quota pras duas versões ao mesmo tempo. O deployment antigo continua de pé, então o pico é a soma dos dois.

O modelo precisa caber na GPU. A `Standard_NC4as_T4_v3` tem 16 GB de memória de GPU. O checkpoint de 15 GB da história deixa quase nada pro runtime CUDA, ativações ou KV cache. Se o arquivo está em FP32, carregar em FP16 corta os pesos mais ou menos pela metade. Senão, escolha uma GPU maior.

## Suas responsabilidades em cada stage

Como engenheiro de infra, você acaba cobrindo o pipeline inteiro:

- **Compute provisioning**: GPU node pools pra training (Dev), VMs de inference pra validação (Staging), clusters GPU com autoscaling pra serving (Prod)
- **Networking**: VNets isoladas pra staging, private endpoints pro model registry, regras de tráfego do endpoint pro canary
- **Storage**: High-throughput blob pra dados de training, low-latency pra model artifacts, retention policies pra versões antigas
- **Secrets management**: Key Vault pra API keys, managed identity pra auth do pipeline, RBAC pro model registry
- **Monitoring**: Dashboards de deployment health, alerting de latência, triggers de rollback automatizado

## Traffic splitting: canary e blue/green pra modelos

Deploy de modelo não é evento binário. Você vai mudando o tráfego aos poucos:

| Padrão | Como funciona | Quando usar |
|--------|--------------|-------------|
| **Canary** | 5-10% do tráfego pro novo modelo, aumenta gradualmente | Default pra a maioria dos deployments |
| **Blue/Green** | Ambiente completo paralelo, switch instantâneo | Quando precisa rollback instantâneo |
| **Shadow** | Novo modelo recebe uma cópia do tráfego real e as respostas dele são descartadas | Quando quer testar sem impactar usuários. No Azure ML, `--mirror-traffic "prod-3=10"`, até 50% |

```bash
# Promover canary pra 100% após validação
az ml online-endpoint update \
  --name sentiment-prod \
  --traffic "prod-2=0 prod-3=100" \
  --resource-group ml-prod-rg \
  --workspace-name ml-prod-ws

# Rollback: devolve tudo pro deployment anterior
az ml online-endpoint update \
  --name sentiment-prod \
  --traffic "prod-2=100 prod-3=0" \
  --resource-group ml-prod-rg \
  --workspace-name ml-prod-ws
```

O rollback só é rápido assim enquanto o `prod-2` continua rodando. Mantenha ele de pé até a versão nova passar por um ciclo completo de tráfego e depois apague, porque deployment ocioso continua cobrando pelas instâncias. A divisão de tráfego não volta sozinha: rollback automático é um alerta de erro, latência ou métrica de qualidade que dispara esse comando. Latência e `5xx` não pegam um modelo que responde rápido e errado, então compare a qualidade das duas versões antes de subir o percentual.

## No próximo post

Agora que modelos estão deployados e servindo tráfego, como saber se estão saudáveis? Se outro `model_final_v2_FIXED.pt` aparecer na sexta, você já tem registry, validação e rollback pra não entrar em pânico. No próximo post: **monitoramento e observabilidade pra IA**, incluindo model drift, GPU metrics, e como detectar degradação antes que o usuário perceba.

## Leitura complementar
- [Azure Machine Learning](https://learn.microsoft.com/azure/machine-learning/)
- [MLflow in Azure Machine Learning](https://learn.microsoft.com/azure/machine-learning/how-to-use-mlflow)

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que reúne a série inteira em ordem de leitura.*
