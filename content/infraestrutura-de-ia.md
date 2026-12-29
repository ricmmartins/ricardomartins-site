---
title: "Infraestrutura de IA: guia completo para engenheiros"
description: "O que é infraestrutura de IA e como operar em produção: GPU, VRAM, storage, Kubernetes, custo, segurança e troubleshooting, com 15 posts em ordem de leitura."
layout: "single"
url: "/infraestrutura-de-ia/"
summary: "O que é infraestrutura de IA, quais são as camadas e por onde começar se você vem de infra, cloud ou SRE."
date: 2026-12-29T10:00:00-05:00
keywords: ["infraestrutura de IA", "infraestrutura para IA", "GPU para IA", "Kubernetes GPU", "VRAM", "MLOps", "Azure OpenAI"]
ShowToc: true
ShowBreadCrumbs: false
---

Infraestrutura de IA é o conjunto de compute, storage, rede, plataforma e operação que treina modelos e os mantém respondendo em produção. Na prática, é GPU alimentada por dado rápido, orquestrada por algo como Kubernetes, com monitoramento, segurança e controle de custo em volta.

Se você já cuida de servidor, rede ou cluster, boa parte disso é familiar. Este guia organiza o que escrevi sobre o assunto para quem vem de infra, cloud ou SRE. Não precisa saber treinar modelo para acompanhar.

## Por onde começar

| Sua situação | Comece por |
|---|---|
| Nunca mexi com IA e venho de infra | [IA para engenheiros de infraestrutura](/ai-para-engenheiros-de-infraestrutura-por-que-ai-precisa-de-voce/) |
| Não entendo o que o time de ML fala | [Glossário infra ↔ IA](/glossario-visual-infra-ai-sua-pedra-de-roseta/) |
| Preciso escolher uma VM com GPU | [Compute para IA](/compute-para-ai-escolhendo-o-hardware-certo/) |
| Tem um job quebrado agora | [Playbook de troubleshooting](/troubleshooting-playbook-os-incidentes-que-vao-te-acordar-as-2am/) |
| A conta da GPU assustou | [Custo de GPU parada](/cost-engineering-para-ai-quando-gpu-idle-custa-mais-que-seu-carro/) |
| Vou colocar o Azure OpenAI em produção | [Tokens, throughput e alta disponibilidade](/azure-openai-em-producao-tokens-throughput-e-alta-disponibilidade/) |

## Treino e inferência pedem infraestruturas diferentes

Essa é a primeira pergunta a fazer quando alguém pede GPU, porque a resposta muda quase tudo que vem depois.

| | Treino | Inferência |
|---|---|---|
| Parece com | Job batch longo | API de alta demanda |
| O que ocupa a memória da GPU | Pesos, gradientes, otimizador e ativações | Pesos e KV cache |
| O que costuma limitar | Memória, rede entre GPUs e leitura de dados | Latência, concorrência e memória |
| Quando falha | Perde o progresso desde o último checkpoint | O usuário percebe na hora |
| Como economizar | Spot com checkpoint e desligar ao terminar | Ajustar réplicas, batching e tamanho do modelo |

Se a sua aplicação só chama um modelo por API, a GPU é problema do provedor. O seu passa a ser quota, latência, custo por token e o que fazer quando a API responde 429.

## As camadas da infraestrutura de IA

### GPU e memória

O tamanho do modelo em disco diz pouco sobre a memória de que ele precisa. Um modelo de 7 bilhões de parâmetros em FP16 tem cerca de 14 GB de pesos. Para treinar esse mesmo modelo com AdamW, a conta passa de 80 GB, porque gradientes e estados do otimizador também moram na GPU. É daí que sai a maioria dos erros de memória.

- [Compute para IA: escolhendo o hardware certo](/compute-para-ai-escolhendo-o-hardware-certo/)
- [GPU deep dive: o que acontece dentro do silício](/gpu-deep-dive-o-que-acontece-dentro-do-silicio/)

### Dados e storage

GPU cara com utilização baixa muitas vezes está esperando disco. Antes de pedir uma placa maior, veja se o pipeline de dados consegue alimentar a que você já tem.

- [Dados e storage para workloads de IA](/dados-e-storage-para-workloads-de-ai/)

### Automação e Kubernetes

Erro de SKU em cluster de GPU custa caro, então Terraform ou Bicep com revisão deixa de ser opcional. No Kubernetes, GPU é um recurso que o scheduler só enxerga quando o device plugin está rodando, e o pod só entra no nó certo se tiver a toleration do taint. Quando falta uma dessas peças, o pod fica em `Pending`.

- [Infrastructure as Code para IA](/infrastructure-as-code-para-ai-automatizando-gpu-clusters/)
- [Platform ops: uma plataforma de IA self-service](/platform-ops-construindo-uma-plataforma-ai-self-service/)

### Modelos em produção

O modelo é mais um artefato para versionar, testar, publicar e reverter. O que muda é que ele pode responder 200 e estar errado.

- [MLOps para quem é de infra](/mlops-ciclo-de-vida-do-modelo-pra-quem-e-de-infra/)
- [Azure OpenAI em produção](/azure-openai-em-producao-tokens-throughput-e-alta-disponibilidade/)

### Monitoramento e segurança

CPU, memória e disco no verde não provam que o modelo está funcionando. Você também precisa olhar memória e temperatura da GPU, tokens, latência e qualidade da resposta. Na segurança, a entrada do usuário pode virar instrução, e um WAF tradicional não foi feito para perceber isso.

- [Monitoramento e observabilidade para IA](/monitoramento-e-observabilidade-para-ai/)
- [Segurança para IA](/seguranca-para-ai-ameacas-que-seu-firewall-nao-pega/)

### Custo e adoção

GPU cobra por hora ligada, com ou sem job. Tag, alerta de orçamento e desligamento automático precisam existir antes da primeira VM.

- [Cost engineering para IA](/cost-engineering-para-ai-quando-gpu-idle-custa-mais-que-seu-carro/)
- [Framework de adoção de IA](/framework-de-adocao-ai-do-entusiasmo-a-governanca/)
- [IA para times de infra: AIOps e além](/ai-use-cases-pra-infra-teams-aiops-e-alem/)

## Erros comuns e o que olhar primeiro

| O que você vê | Primeira suspeita | O que rodar |
|---|---|---|
| [`CUDA out of memory`](/cuda-out-of-memory-como-resolver/) | Batch, tamanho da sequência ou conta de memória errada | `nvidia-smi` |
| Pod com GPU em `Pending` | Toleration, quota ou limite do autoscaler | `kubectl describe pod` |
| `couldn't communicate with the NVIDIA driver` | Driver quebrado depois de atualizar o kernel | `dkms status` |
| HTTP 429 no Azure OpenAI | Limite de tokens ou de requisições por minuto | Os headers da resposta |
| GPU ligada com utilização baixa | Leitura de dados lenta | `nvidia-smi dmon -s u` |

Sintoma, causa e correção de cada um estão no [playbook de troubleshooting](/troubleshooting-playbook-os-incidentes-que-vao-te-acordar-as-2am/) e no [GPU deep dive](/gpu-deep-dive-o-que-acontece-dentro-do-silicio/).

## Guias rápidos e laboratórios

Posts curtos, cada um sobre um problema específico. Sai um novo a cada poucos dias.

{{< guia_posts >}}

## Para praticar

- [AI Infra Visual](https://ricmmartins.github.io/ai-infra-visual/pt/): 26 lições interativas em português. Você mexe num controle e vê o KV cache encher a GPU ou um 429 aparecer.
- [AI for Infrastructure Professionals](https://ai4infra.com): o livro que deu origem à série, gratuito e em inglês.
- [AI Infrastructure for Architects](https://github.com/ricmmartins/ai-infrastructure-for-architects): trade-offs, inferência em escala, RAG e agentes, em português e inglês.

## Perguntas frequentes

### Preciso saber machine learning para trabalhar com infraestrutura de IA?

Não para começar. Você precisa entender o que o modelo consome (memória, throughput, rede) e como ele falha. Matemática de treino é trabalho do time de ML.

### Preciso de GPU para aprender?

Para boa parte, não. Conta de memória, taints e tolerations, Terraform, quota e tratamento de 429 dá para estudar sem uma. Para ver `nvidia-smi` com carga de verdade, uma VM pequena com GPU por algumas horas resolve, desde que você apague tudo no final.

### Toda aplicação de IA precisa de Kubernetes?

Não. Se você consome um modelo por API, o Kubernetes pode nem entrar na conversa. Ele passa a valer a pena quando há vários modelos ou times dividindo GPU, ou quando sua operação já roda nele.

### Qual a diferença entre infraestrutura de IA e MLOps?

Infraestrutura de IA é a base onde o modelo roda. MLOps é o processo que leva o modelo do experimento até essa base e o mantém atualizado. Em time pequeno, costuma ser a mesma pessoa.
