---
title: "3 da manhã, o site caiu e o log não diz nada"
slug: onduty-3-da-manha-site-caiu
description: "Por que criei o onduty: diagnóstico de servidores Linux em modo somente leitura, com evidências, explicações opcionais por AI e pontos cegos documentados."
summary: "Anos de plantão de fim de semana viraram o onduty, um binário que diagnostica servidores Linux e mostra a evidência de cada afirmação."
date: 2026-12-16
draft: false
categories:
  - Linux
  - AI
tags:
  - onduty
  - on-call
  - troubleshooting
  - open-source
translationKey: onduty-3am-site-down
---

Quem já fez plantão conhece a sequência. O celular vibra, você acorda sem saber onde está, abre o notebook com um olho só e digita `ssh` antes de lembrar a senha da VPN.

Passei anos fazendo cobertura de fim de semana para a Rimu Hosting, uma empresa de hospedagem da Nova Zelândia. Fim de semana, fuso invertido, servidor de cliente que eu nunca tinha visto antes, e a pergunta de sempre: por onde eu começo?

Depois de muitos plantões, uma coisa ficou clara: quase nunca era algo inédito. Era a mesma dúzia de problemas, em ordem diferente:

- o disco encheu (ou estava enchendo rápido e ninguém viu);
- o OOM killer derrubou o nginx, e o nginx não explica por que caiu;
- alguém mexeu no `nginx.conf` na sexta à tarde;
- o certificado venceu porque a renovação falhava calada há meses;
- o MySQL ficou sem conexões, o PHP-FPM sem workers;
- o fail2ban baniu o próprio admin.

E os primeiros 20 minutos eram sempre os mesmos: `df -h`, `free -m`, `dmesg | tail`, `journalctl -xe`, `ss -ltnp`, olhar o log certo, ligar os pontos.

## Por que não usar uma das ferramentas de AI que já existem?

Olhei várias. As boas assumem Kubernetes, Prometheus, um time de SRE e uma stack de observabilidade montada. Só que a maioria dos servidores que eu vi na vida é uma VPS ou uma VM na nuvem, sem nada disso. É justamente ali que ninguém tem plantão estruturado.

Então escrevi o **onduty**.

## O que ele faz

Um binário só, uns 10 MB. Você roda no servidor e ele devolve o que está errado, por quê, e a evidência de cada afirmação.

```text
   servidor quebrado
          │
          ▼
  ┌────────────────┐   só leitura: /proc, /sys, journald,
  │    coletar     │   logs, ss, df, systemctl
  └───────┬────────┘
          ▼
  ┌────────────────┐   checagens determinísticas,
  │   playbooks    │   cada achado com evidência [E1]
  └───────┬────────┘
          ▼
  ┌────────────────┐   senhas, tokens, chaves
  │   mascarar     │   nunca saem da máquina
  └───────┬────────┘
          ▼
  ┌────────────────┐   opcional: veredito, cadeia de
  │  LLM explica   │   causa e 3 próximos passos
  └────────────────┘
```

Três regras guiaram tudo:

1. **Ele só olha, nunca mexe.** Os comandos saem de uma lista fechada de operações de leitura. O próximo passo é sugerido, nunca executado.
2. **Sem evidência, sem afirmação.** Os playbooks acham os fatos. A AI só explica e conecta, e se ela citar uma evidência que não existe, o relatório avisa.
3. **Ele diz o que não conseguiu ver.** Rodou sem root? O relatório lista os pontos cegos em vez de dizer que está tudo bem.

A AI é opcional, e quem escolhe o modelo é você: Claude por padrão, qualquer API compatível com OpenAI (OpenAI, Azure OpenAI, Gemini, Groq, OpenRouter) ou um modelo local no Ollama. Com modelo local, o relatório avisa que nada saiu da sua rede. Com `--offline`, nada sai da máquina.

## Como eu sei que funciona

Cada problema virou um container que se quebra sozinho, do jeito que um servidor de verdade quebra. São 39 cenários, testados em Ubuntu 24.04, Debian 12, AlmaLinux 9 e Rocky 9, e também em versões antigas até o CentOS 7 e em arm64. Dez deles são servidores saudáveis com log barulhento: ali o onduty tem que ficar calado.

O teste que mais importa é o **cego**: falhas escritas à parte, que nunca foram usadas para ajustar o onduty. São dois conjuntos. Os dois foram escritos por um agente de AI separado, que nunca viu o código. O primeiro, feito só a partir da especificação, hoje dá **12 de 12**.

O segundo foi um choque de realidade: **2 de 11**. Os nove que o onduty não pega (disco montado só-leitura, tabela do MariaDB corrompida, limite de processos do usuário, certificado com nome errado e outros) estão no README, com nome e tudo, e são a lista da v0.3. Ferramenta que esconde ponto cego não é ferramenta em que você confia às 3 da manhã.

## Teste aí

```sh
curl -fsSL https://raw.githubusercontent.com/opsonduty/onduty/main/install.sh | sudo sh
sudo onduty diagnose
```

É grátis e open source (Apache-2.0): [github.com/opsonduty/onduty](https://github.com/opsonduty/onduty). O que eu mais quero ouvir é: **o que quebra no seu servidor e ele ainda não pega?**
