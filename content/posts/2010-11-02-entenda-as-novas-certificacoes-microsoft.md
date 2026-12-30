---
slug: "entenda-as-novas-certificacoes-microsoft"
aliases:
  - "/2010/11/02/entenda-as-novas-certificacoes-microsoft/"
  - "/posts/entenda-as-novas-certificacoes-microsoft/"
title: "Certificações Microsoft: quais existem hoje e por onde começar"
date: '2010-11-02T04:22:52-04:00'
lastmod: 2026-12-30T16:00:00-05:00
description: "Guia das certificações Microsoft de Azure e infraestrutura: níveis, validade, renovação gratuita, o que saiu em 2026 e a ordem que faz sentido."
categories:
  - Carreira
tags:
  - carreira
  - certificação
  - microsoft
  - azure
---

Para quem trabalha com infraestrutura, o caminho mais comum é **AZ-900** se você está começando na nuvem, **AZ-104** se já administra servidores e **AZ-305** quando passar a desenhar soluções.

Este post é de 2010 e explicava MCTS e MCITP, que não existem mais. Foi reescrito em dezembro de 2026. As provas mudam bastante, então confirme na página oficial antes de pagar.

## Como funcionam os níveis

| Nível | Para quem | Validade |
|---|---|---|
| Fundamentals | Quem está começando | Não expira |
| Associate | Quem já faz o trabalho no dia a dia | 1 ano |
| Expert | Quem desenha e lidera | 1 ano |
| Specialty | Quem trabalha com um tema específico | 1 ano |

A [renovação é gratuita](https://learn.microsoft.com/credentials/certifications/renew-your-microsoft-certification-faq). É uma avaliação online, sem fiscal, liberada seis meses antes do vencimento. Se você perder o prazo, precisa fazer a prova paga de novo.

Existe também o [Applied Skills](https://learn.microsoft.com/credentials/support/applied-skills-faq), que é outra coisa. Você resolve um laboratório sobre um cenário específico, em vez de responder a uma prova sobre um cargo inteiro. Não expira.

## As provas para quem é de infraestrutura

| Prova | Certificação | Nível |
|---|---|---|
| AZ-900 | Azure Fundamentals | Fundamentals |
| AI-901 | Azure AI Fundamentals | Fundamentals |
| AZ-104 | Azure Administrator | Associate |
| AZ-700 | Azure Network Engineer | Associate |
| SC-500 | Cloud and AI Security Engineer | Associate |
| AI-103 | Azure AI Apps and Agents Developer | Associate |
| AZ-305 | Azure Solutions Architect | Expert |
| AZ-401 | Agentic DevOps Engineer | Expert |

O AZ-305 sozinho não dá o título de arquiteto. Você também precisa do AZ-104 ativo. Dá para fazer as provas em qualquer ordem, mas a certificação só sai com as duas.

## O que saiu, para você não estudar a prova errada

Muito material antigo ainda aparece na busca. Estas provas foram trocadas:

| Saiu | Quando | No lugar |
|---|---|---|
| AI-900 | 30/06/2026 | AI-901 |
| AI-102 | 30/06/2026 | AI-103 |
| AZ-500 | 31/08/2026 | SC-500 |
| **AZ-400** | **01/02/2027** | **AZ-401** |

**Se você está estudando para o AZ-400**, a [última data é 1º de fevereiro de 2027](https://learn.microsoft.com/credentials/support/retired-certification-exams). Depois dela não dá para tirar nem renovar. Se a prova já está marcada para janeiro, vá em frente. Se você ainda vai começar, estude para o [AZ-401](https://learn.microsoft.com/credentials/certifications/agentic-devops-engineer-expert/) e veja na página se ele ainda está em beta.

A Microsoft publica a [lista de provas com data para sair](https://learn.microsoft.com/credentials/support/retired-certification-exams). Vale olhar antes de comprar curso ou agendar.

## Por onde começar

**Nunca usei nuvem.** Faça o AZ-900. É uma prova de conceitos, boa para aprender o vocabulário. Sozinha, ela não prova que você sabe operar.

**Já administro Linux ou Windows.** Pode ir direto ao AZ-104. O AZ-900 não é pré-requisito. É a prova que mais se parece com o trabalho de sysadmin: rede, identidade, máquina virtual, armazenamento e monitoramento.

**Sou de redes.** AZ-104 e depois AZ-700.

**Sou de segurança.** AZ-104 e depois SC-500.

**Quero trabalhar com IA.** AI-901 dá a base. O AI-103 pede Python e é voltado para quem constrói aplicações. Para operar a infraestrutura de IA, o AZ-104 ajuda mais, junto com Kubernetes e GPU. O que muda nesse trabalho está no guia de [infraestrutura de IA](/infraestrutura-de-ia/).

## Como estudar

1. Leia o guia oficial da prova. Ele lista cada assunto cobrado e o peso de cada parte.
2. Pratique em uma assinatura de verdade. Ler sobre rede virtual não ensina a achar a regra que bloqueou o tráfego.
3. Faça o simulado gratuito da Microsoft e volte aos assuntos em que errou.
4. Só então marque a data. A nota mínima é 700.

Para a parte prática, mantenho o [Azure Cert Prep](https://azurecertprep.github.io/), gratuito e em inglês, com desafios para as provas de Azure desta página. Ele ainda cobre o AZ-400, e não o AZ-401.

## Tenho MCSA, MCSE ou MCITP. Ainda vale?

Continua no seu histórico, mas mostra conhecimento de produtos antigos. Coloque no currículo como parte da trajetória. Para uma vaga atual, o recrutador vai procurar as provas novas.
