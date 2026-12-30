---
slug: "plano-de-estudos-infraestrutura-de-ia"
title: "Plano de estudos de infraestrutura de IA em 12 semanas"
description: "Um roteiro gratuito de 12 semanas para quem vem de infra, cloud ou SRE: GPU, Kubernetes, inferência, monitoramento e custo, com laboratórios sem GPU."
date: 2027-02-23T08:00:00-05:00
categories:
  - AI
  - Carreira
tags:
  - ai
  - infraestrutura
  - gpu
  - kubernetes
  - carreira
  - certificacao
  - laboratorio
---

Este plano é para quem já trabalha com Linux, redes ou nuvem e quer operar cargas de IA. São 12 semanas, de 4 a 5 horas cada, e dá para fazer quase tudo de graça em um notebook sem GPU.

Você não precisa aprender a treinar modelos. Precisa saber quanto de memória um modelo consome, onde ele roda, como falha e quanto custa. A cada semana, produza alguma coisa: um comando que funcionou, uma conta, um diagnóstico escrito.

## Antes de começar

Você deve conseguir fazer isto sem consultar muito:

- navegar no Linux, ler log com `journalctl` e entender um serviço do systemd;
- subir um contêiner e publicar uma porta;
- criar um Deployment e investigar um pod com `kubectl describe`.

Se o terceiro item travar, gaste duas ou três semanas em Kubernetes primeiro. O [From Server to Cluster](https://fromservertocluster.com) foi feito para quem vem de Linux.

## Semanas 1 a 3: o que a IA consome

| Semana | Leia | Faça | Pronto quando |
|---|---|---|---|
| 1 | [IA para engenheiros de infraestrutura](/ai-para-engenheiros-de-infraestrutura-por-que-ai-precisa-de-voce/) e o [glossário](/glossario-visual-infra-ai-sua-pedra-de-roseta/) | Rode um [LLM no seu servidor Linux](/llm-no-seu-servidor-linux/) | Você mediu os tokens por segundo da sua máquina |
| 2 | [GPU deep dive](/gpu-deep-dive-o-que-acontece-dentro-do-silicio/) | Lições de GPU do [AI Infra Visual](https://ricmmartins.github.io/ai-infra-visual/pt/) | Você explica por que uma GPU a 100% pode estar fazendo pouco |
| 3 | [Quanta VRAM para rodar um LLM](/quanta-vram-para-rodar-llm/) | Faça a conta de um modelo de 8B para 10 usuários, no papel, e confira na calculadora | Você sabe separar pesos de KV cache |

A semana 3 é a mais importante do plano. Boa parte das conversas sobre GPU é essa conta com outros nomes.

## Semanas 4 a 6: GPU no Kubernetes

| Semana | Leia | Faça | Pronto quando |
|---|---|---|---|
| 4 | [Kubernetes com GPU sem ter uma GPU](/kubernetes-gpu-simulada/) | Monte o cluster com 4 GPUs simuladas | Você provoca um `Pending` e um erro de cota e sabe diferenciar os dois |
| 5 | [Pod com GPU em Pending](/pod-gpu-pending-kubernetes-como-resolver/) | [Laboratório do pod em Pending](/incidente-01-pod-gpu-pending/) | O verificador passou sem você olhar a solução |
| 6 | [Infrastructure as Code para IA](/infrastructure-as-code-para-ai-automatizando-gpu-clusters/) | [Laboratório do driver quebrado](/incidente-03-driver-gpu-quebrado/) | Você escreveu um roteiro para `nvidia-smi` que parou de responder |

## Semanas 7 a 9: servir modelos

| Semana | Leia | Faça | Pronto quando |
|---|---|---|---|
| 7 | [O que é vLLM](/o-que-e-vllm/) e [Ollama ou vLLM](/ollama-ou-vllm/) | Rode o teste de fila com 1 e com 8 requisições | Você tem uma tabela com os seus números |
| 8 | [CUDA out of memory](/cuda-out-of-memory-como-resolver/) | [Laboratório de memória](/incidente-04-cuda-out-of-memory/) | Você corrige sem pedir uma GPU maior |
| 9 | [Azure OpenAI em produção](/azure-openai-em-producao-tokens-throughput-e-alta-disponibilidade/) | [Laboratório do 429](/incidente-02-azure-openai-429/) | Você explica por que tentar de novo na hora piora o problema |

## Semanas 10 a 12: operar

| Semana | Leia | Faça | Pronto quando |
|---|---|---|---|
| 10 | [Monitorar GPU com Prometheus e Grafana](/monitorar-gpu-prometheus-grafana/) | Suba o painel com o exporter simulado | O alerta de GPU parada disparou |
| 11 | [Monitoramento e observabilidade para IA](/monitoramento-e-observabilidade-para-ai/) | [Laboratório de latência p99](/incidente-05-latencia-p99-llm/) | Você mostra por que a média escondeu o problema |
| 12 | [Cost engineering para IA](/cost-engineering-para-ai-quando-gpu-idle-custa-mais-que-seu-carro/) e [LLM próprio ou API](/llm-proprio-ou-api/) | Escreva a recomendação para um caso do seu trabalho, com a conta, sem dados internos | Outra pessoa entendeu e discordou de alguma coisa |

## E a GPU de verdade?

Uma tarde basta para ver o que a simulação não mostra: o `nvidia-smi` com carga, o tempo de subida do vLLM e a memória enchendo. Eu deixaria para depois da semana 8, quando você já sabe o que procurar.

No Azure, peça a quota antes, porque uma assinatura nova pode não ter nenhuma para GPU. Crie tudo em um grupo de recursos separado, defina um alerta de orçamento e apague o grupo no fim do dia. Desligar a VM pelo sistema operacional não interrompe a cobrança. Ela precisa ficar no estado [desalocado](https://learn.microsoft.com/azure/virtual-machines/states-billing), e o disco continua cobrando mesmo assim.

## Certificação: qual e quando

Certificação ajuda a passar por filtro de currículo e a dar ordem ao estudo. Nenhuma delas substitui os laboratórios. Informações conferidas em 30 de dezembro de 2026:

| Prova | Para quem | Detalhes |
|---|---|---|
| [NVIDIA NCA-AIIO](https://www.nvidia.com/en-us/learn/certification/ai-infrastructure-operations-associate) | A mais próxima deste plano | US$ 125, 50 questões, 1 hora, em inglês, válida por 2 anos |
| [CKA](https://www.cncf.io/training/certification/cka/) | Quem vai operar GPU no Kubernetes | US$ 445, 2 horas, prova prática, válida por 2 anos, com uma segunda tentativa |
| [AZ-104](https://learn.microsoft.com/credentials/certifications/resources/study-guides/az-104) | Quem trabalha com Azure e ainda não tem a base | Administração do Azure, sem foco em IA |
| [AI-300](https://learn.microsoft.com/credentials/certifications/resources/study-guides/ai-300) | Quem vai cuidar de MLOps no Azure | Pede experiência com Python e ciência de dados |

Eu faria a NCA-AIIO perto da semana 12. Os [temas da prova](https://www.nvidia.com/en-us/learn/certification/ai-infrastructure-operations-associate) se dividem em infraestrutura (40%), conhecimentos de IA (38%) e operação (22%). Este plano não cobre tudo: estude à parte rede de datacenter, DPU, energia e refrigeração.

Cuidado com listas antigas. As provas AI-900, AI-102 e DP-100 [foram aposentadas em junho de 2026](https://learn.microsoft.com/credentials/support/retired-certification-exams), e a AZ-400 tinha aposentadoria marcada para 1º de fevereiro de 2027.

## O que mostrar no final

Um repositório público com três coisas vale mais em uma entrevista do que a lista do que você leu:

1. A sua tabela do teste de fila, com a descrição da máquina.
2. Um diagnóstico de um dos laboratórios, no formato sintoma, causa, correção e prevenção.
3. Uma conta de custo com as premissas escritas.

Se 12 semanas não couberem agora, faça as semanas 3, 4 e 8. Elas cobrem memória, agendamento e o erro mais comum, e cabem em um mês.

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/), que tem os textos em ordem de leitura.*
